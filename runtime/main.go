// se-runtime is the helper env-builder puts in every task image, at /opt/superevolve/bin/se-runtime. It is one
// static binary (CGO_ENABLED=0), so it runs on any x86-64 base and never depends on the task's own
// tools:
//
//	se-runtime capture [NAME...]  a build step, as the task's last USER in its last WORKDIR: records the
//	                      step's environment (the image's config ENV, the base's included), without
//	                      the build-only ARG names given, the proxy variables and BuildKit's own
//	                      tracing variables, the user and the working directory, in /tmp/.supereval
//	se-runtime finish             a build step, as root: refuses a base the trial cannot run on, else moves
//	                      the records to /var/lib/harbor/image-env (0600), /var/lib/harbor/image-user
//	                      (0644), which Harbor reads on a prebuilt template, and
//	                      /var/lib/supereval/workdir (0644)
//	se-runtime listen <port>      the sandbox's start command: answers 200 on every path, which is what the
//	                      cloud waits for before it hands out the sandbox
package main

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"os/user"
	"path/filepath"
	"strconv"
	"strings"
)

const (
	exitFailed      = 1
	exitUsage       = 2
	exitUnsupported = 3
	// The line env-builder looks for in a failed build to answer env_base_unsupported.
	unsupportedPrefix = "supereval-env: base unsupported: "
)

// The variables that point a build at env-builder's egress proxy. BuildKit hands them to every
// RUN step without storing them in the image, so they are not part of the image's environment.
var proxyNames = map[string]bool{
	"HTTP_PROXY": true, "HTTPS_PROXY": true, "FTP_PROXY": true, "NO_PROXY": true, "ALL_PROXY": true,
	"http_proxy": true, "https_proxy": true, "ftp_proxy": true, "no_proxy": true, "all_proxy": true,
}

// The tracing variables BuildKit gives every RUN step (recorded 2026-12-03, moby/buildkit
// v0.28.0): the trace context by name, the exporter settings by the values BuildKit sets, so a
// task's own OTEL setting is kept.
var buildkitTracing = map[string]string{
	"TRACEPARENT": "", "TRACESTATE": "", "OTEL_TRACE_PARENT": "", "OTEL_TRACE_STATE": "",
	"OTEL_TRACES_EXPORTER":               "otlp",
	"OTEL_EXPORTER_OTLP_TRACES_ENDPOINT": "unix:///dev/otel-grpc.sock",
	"OTEL_EXPORTER_OTLP_TRACES_PROTOCOL": "grpc",
}

// buildOnly reports whether an entry of a RUN step's environment belongs to the build, not the image.
func buildOnly(name, value string, dropped map[string]bool) bool {
	if dropped[name] || proxyNames[name] {
		return true
	}
	set, traced := buildkitTracing[name]
	return traced && (set == "" || set == value)
}

// What the trial runs with: the E2B SDK runs every command with bash -l -c; Harbor's agents and
// verifiers use git, tmux, curl and ps.
var requiredTools = []string{"git", "tmux", "curl", "ps"}

// layout is where things are in the image.
type layout struct {
	captureDir  string
	harborDir   string
	workdirFile string
	bash        string
	node        string
}

var imageLayout = layout{
	captureDir:  "/tmp/.supereval",
	harborDir:   "/var/lib/harbor",
	workdirFile: "/var/lib/supereval/workdir",
	bash:        "/bin/bash",
	node:        "/opt/superevolve/node/bin/node",
}

func main() {
	os.Exit(run(os.Args[1:], imageLayout, os.Environ(), os.Stdout))
}

func run(args []string, l layout, environ []string, out io.Writer) int {
	if len(args) == 0 {
		fmt.Fprintln(out, "usage: se-runtime capture [NAME...] | se-runtime finish | se-runtime listen <port>")
		return exitUsage
	}
	switch args[0] {
	case "capture":
		if err := capture(l, environ, args[1:]); err != nil {
			fmt.Fprintln(out, unsupportedPrefix+err.Error())
			return exitUnsupported
		}
		return 0
	case "finish":
		return finish(l, out)
	case "listen":
		port, err := parsePort(args[1:])
		if err != nil {
			fmt.Fprintln(out, "se-runtime listen: "+err.Error())
			return exitUsage
		}
		fmt.Fprintln(out, "se-runtime listen: "+http.ListenAndServe(":"+strconv.Itoa(port), listener()).Error())
		return exitFailed
	}
	fmt.Fprintf(out, "se: unknown command %q\n", args[0])
	return exitUsage
}

func capture(l layout, environ []string, drop []string) error {
	dropped := map[string]bool{}
	for _, name := range drop {
		dropped[name] = true
	}
	var env bytes.Buffer
	for _, entry := range environ {
		name, value, _ := strings.Cut(entry, "=")
		if !buildOnly(name, value, dropped) {
			env.WriteString(entry + "\x00")
		}
	}
	workdir, err := os.Getwd()
	if err != nil {
		return fmt.Errorf("the working directory cannot be read: %w", err)
	}
	who := currentUser()
	if err := os.MkdirAll(l.captureDir, 0o700); err != nil {
		return fmt.Errorf("%s cannot be created as %s: %w", l.captureDir, who, err)
	}
	for name, content := range map[string]string{"env": env.String(), "user": who, "workdir": workdir} {
		if err := os.WriteFile(filepath.Join(l.captureDir, name), []byte(content), 0o600); err != nil {
			return fmt.Errorf("%s cannot be written as %s: %w", l.captureDir, who, err)
		}
	}
	return nil
}

// currentUser is the user's name, or its uid when it has none: Harbor's own capture runs
// `id -un 2>/dev/null || id -u`.
func currentUser() string {
	uid := strconv.Itoa(os.Getuid())
	found, err := user.LookupId(uid)
	if err != nil {
		return uid
	}
	return found.Username
}

func finish(l layout, out io.Writer) int {
	records := map[string][]byte{}
	for _, name := range []string{"env", "user", "workdir"} {
		content, err := os.ReadFile(filepath.Join(l.captureDir, name))
		if err != nil {
			fmt.Fprintf(out, "se-runtime finish: se-runtime capture did not run before it: %v\n", err)
			return exitFailed
		}
		records[name] = content
	}
	environ := strings.Split(strings.TrimSuffix(string(records["env"]), "\x00"), "\x00")
	if problems := unsupported(l, environ); len(problems) > 0 {
		fmt.Fprintln(out, unsupportedPrefix+strings.Join(problems, "; "))
		return exitUnsupported
	}
	if err := install(l, records); err != nil {
		fmt.Fprintln(out, "se-runtime finish: "+err.Error())
		return exitFailed
	}
	return 0
}

// unsupported is every reason the trial cannot run on this image, empty when it can.
func unsupported(l layout, environ []string) []string {
	var problems []string
	if !executable(l.bash) {
		problems = append(problems, "missing bash ("+l.bash+"), which every command of a trial runs in")
	}
	var path string
	for _, entry := range environ {
		if value, found := strings.CutPrefix(entry, "PATH="); found {
			path = value
		}
	}
	var missing []string
	for _, tool := range requiredTools {
		if lookPath(tool, path) == "" {
			missing = append(missing, tool)
		}
	}
	if len(missing) > 0 {
		problems = append(problems, "missing on PATH: "+strings.Join(missing, ", "))
	}
	if output, err := runs(environ, l.node, "--version"); err != nil {
		problems = append(problems, fmt.Sprintf("the dsh runtime's node does not run (it needs glibc 2.28 or later): %v: %s", err, output))
	} else if dsh := lookPath("dsh", path); dsh == "" {
		problems = append(problems, "dsh is not on PATH")
	} else if output, err := runs(environ, dsh, "--version"); err != nil {
		problems = append(problems, fmt.Sprintf("dsh --version failed: %v: %s", err, output))
	}
	return problems
}

// runs runs a program with the image's environment and answers its output on one line.
func runs(environ []string, program string, args ...string) (string, error) {
	cmd := exec.Command(program, args...)
	cmd.Env = environ
	output, err := cmd.CombinedOutput()
	return strings.Join(strings.Fields(string(output)), " "), err
}

func install(l layout, records map[string][]byte) error {
	files := []struct {
		path    string
		content []byte
		mode    os.FileMode
	}{
		{filepath.Join(l.harborDir, "image-env"), records["env"], 0o600},
		{filepath.Join(l.harborDir, "image-user"), records["user"], 0o644},
		{l.workdirFile, records["workdir"], 0o644},
	}
	for _, file := range files {
		dir := filepath.Dir(file.path)
		if err := os.MkdirAll(dir, 0o755); err != nil {
			return err
		}
		if err := os.Chmod(dir, 0o755); err != nil {
			return err
		}
		if err := os.WriteFile(file.path, file.content, file.mode); err != nil {
			return err
		}
		// WriteFile's mode passes through the umask.
		if err := os.Chmod(file.path, file.mode); err != nil {
			return err
		}
	}
	return os.RemoveAll(l.captureDir)
}

// lookPath finds an executable file on the absolute directories of path.
func lookPath(name, path string) string {
	for _, dir := range filepath.SplitList(path) {
		if !filepath.IsAbs(dir) {
			continue
		}
		if candidate := filepath.Join(dir, name); executable(candidate) {
			return candidate
		}
	}
	return ""
}

func executable(path string) bool {
	info, err := os.Stat(path)
	return err == nil && info.Mode().IsRegular() && info.Mode().Perm()&0o111 != 0
}

func parsePort(args []string) (int, error) {
	if len(args) != 1 {
		return 0, errors.New("usage: se-runtime listen <port>")
	}
	port, err := strconv.Atoi(args[0])
	if err != nil || port < 1 || port > 65535 {
		return 0, fmt.Errorf("the port %q is not 1-65535", args[0])
	}
	return port, nil
}

func listener() http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = io.WriteString(w, "ok\n")
	})
}
