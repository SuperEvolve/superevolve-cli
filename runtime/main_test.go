package main

import (
	"bytes"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
)

// testLayout is an image's paths under a temporary root; bin holds the tools on PATH.
func testLayout(t *testing.T) (layout, string) {
	t.Helper()
	root := t.TempDir()
	bin := filepath.Join(root, "usr/bin")
	if err := os.MkdirAll(bin, 0o755); err != nil {
		t.Fatal(err)
	}
	return layout{
		captureDir:  filepath.Join(root, "tmp/.supereval"),
		harborDir:   filepath.Join(root, "var/lib/harbor"),
		workdirFile: filepath.Join(root, "var/lib/supereval/workdir"),
		bash:        filepath.Join(root, "bin/bash"),
		node:        filepath.Join(root, "opt/superevolve/node/bin/node"),
	}, bin
}

func script(t *testing.T, path, body string) {
	t.Helper()
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, []byte("#!/bin/sh\n"+body+"\n"), 0o755); err != nil {
		t.Fatal(err)
	}
}

// A base with everything the trial needs: bash, a node that runs, dsh and the four tools.
func supportedBase(t *testing.T, l layout, bin string) {
	script(t, l.bash, "exit 0")
	script(t, l.node, "echo v22.0.0")
	for _, tool := range []string{"dsh", "git", "tmux", "curl", "ps"} {
		script(t, filepath.Join(bin, tool), "echo "+tool+" 1.0")
	}
}

func read(t *testing.T, path string) string {
	t.Helper()
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	return string(raw)
}

// capture records the build step's own environment without the build-only ARG names it is given
// and without the proxy variables env-builder hands every build, NUL-terminated as
// /proc/<pid>/environ is (Harbor's image-env contract), with the user and the working directory.
func TestCaptureRecordsTheImagesEnvironmentUserAndWorkdir(t *testing.T) {
	l, bin := testLayout(t)
	environ := []string{"PATH=" + bin, "LANG=C.UTF-8", "TOKEN=test-placeholder", "HTTP_PROXY=http://proxy.example.org:3128", "https_proxy=http://proxy.example.org:3128",
		"NO_PROXY=", "all_proxy=x", "MULTI=a\nb", "EMPTY="}
	var out bytes.Buffer
	if code := run([]string{"capture", "TOKEN"}, l, environ, &out); code != 0 {
		t.Fatalf("exit %d: %s", code, out.String())
	}
	if got := read(t, filepath.Join(l.captureDir, "env")); got != "PATH="+bin+"\x00LANG=C.UTF-8\x00MULTI=a\nb\x00EMPTY=\x00" {
		t.Fatalf("env %q", got)
	}
	wd, _ := os.Getwd()
	if got := read(t, filepath.Join(l.captureDir, "workdir")); got != wd {
		t.Fatalf("workdir %q, want %q", got, wd)
	}
	if got := read(t, filepath.Join(l.captureDir, "user")); got == "" || got == strconv.Itoa(os.Getuid()) && os.Getuid() == 0 {
		t.Fatalf("user %q: root has a name in /etc/passwd", got)
	}
}

// BuildKit gives every RUN step its own tracing variables (recorded 2026-12-03 with
// moby/buildkit v0.28.0-rootless): they describe the build, not the image, and are left out. A
// task's own OTEL setting with another value is kept.
func TestCaptureLeavesOutBuildKitsTracingVariables(t *testing.T) {
	l, _ := testLayout(t)
	environ := []string{"PATH=/bin", "OTEL_TRACES_EXPORTER=none",
		"OTEL_TRACES_EXPORTER=otlp", "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=unix:///dev/otel-grpc.sock", "OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=grpc",
		"OTEL_TRACE_PARENT=00-41cfcf3757777a2d4d31f303079d22d9-8930832219649179-01", "TRACEPARENT=00-41cfcf3757777a2d4d31f303079d22d9-8930832219649179-01",
		"TRACESTATE=k=v", "OTEL_TRACE_STATE=k=v", "OTEL_SERVICE_NAME=task"}
	var out bytes.Buffer
	if code := run([]string{"capture"}, l, environ, &out); code != 0 {
		t.Fatalf("exit %d: %s", code, out.String())
	}
	if got := read(t, filepath.Join(l.captureDir, "env")); got != "PATH=/bin\x00OTEL_TRACES_EXPORTER=none\x00OTEL_SERVICE_NAME=task\x00" {
		t.Fatalf("env %q", got)
	}
}

func TestFinishInstallsTheCaptureWhereHarborReadsIt(t *testing.T) {
	l, bin := testLayout(t)
	supportedBase(t, l, bin)
	var out bytes.Buffer
	if code := run([]string{"capture"}, l, []string{"PATH=/usr/local/bin:" + bin, "A=1"}, &out); code != 0 {
		t.Fatalf("capture exit %d: %s", code, out.String())
	}
	if code := run([]string{"finish"}, l, nil, &out); code != 0 {
		t.Fatalf("finish exit %d: %s", code, out.String())
	}
	for path, mode := range map[string]os.FileMode{
		filepath.Join(l.harborDir, "image-env"):  0o600,
		filepath.Join(l.harborDir, "image-user"): 0o644,
		l.workdirFile:                            0o644,
		l.harborDir:                              0o755 | os.ModeDir,
	} {
		info, err := os.Stat(path)
		if err != nil || info.Mode() != mode {
			t.Errorf("%s: %v mode %v, want %v", path, err, info.Mode(), mode)
		}
	}
	if got := read(t, filepath.Join(l.harborDir, "image-env")); got != "PATH=/usr/local/bin:"+bin+"\x00A=1\x00" {
		t.Fatalf("image-env %q", got)
	}
	if _, err := os.Stat(l.captureDir); !os.IsNotExist(err) {
		t.Fatalf("the capture directory is still there: %v", err)
	}
}

// A base the trial cannot run on is refused with every reason at once, in the line env-builder
// reads (env_base_unsupported), and nothing is installed.
func TestFinishRefusesABaseThatLacksWhatTheTrialNeeds(t *testing.T) {
	l, bin := testLayout(t)
	script(t, l.node, "echo 'node: /lib/x86_64-linux-gnu/libc.so.6: version GLIBC_2.28 not found' >&2; exit 1")
	script(t, filepath.Join(bin, "curl"), "exit 0")
	script(t, filepath.Join(bin, "dsh"), "exit 0")
	var out bytes.Buffer
	if code := run([]string{"capture"}, l, []string{"PATH=" + bin}, &out); code != 0 {
		t.Fatalf("capture exit %d: %s", code, out.String())
	}
	out.Reset()
	if code := run([]string{"finish"}, l, nil, &out); code != exitUnsupported {
		t.Fatalf("finish exit %d: %s", code, out.String())
	}
	line := strings.TrimSpace(out.String())
	for _, want := range []string{"supereval-env: base unsupported: ", "bash (" + l.bash + ")", "missing on PATH: git, tmux, ps", "GLIBC_2.28"} {
		if !strings.Contains(line, want) {
			t.Errorf("%q lacks %q", line, want)
		}
	}
	if strings.Count(line, "\n") != 0 {
		t.Errorf("the reason is not one line: %q", line)
	}
	if _, err := os.Stat(l.harborDir); !os.IsNotExist(err) {
		t.Fatalf("something was installed: %v", err)
	}
}

func TestDshThatDoesNotRunIsRefused(t *testing.T) {
	l, bin := testLayout(t)
	supportedBase(t, l, bin)
	script(t, filepath.Join(bin, "dsh"), "echo 'cannot find module' >&2; exit 1")
	var out bytes.Buffer
	run([]string{"capture"}, l, []string{"PATH=" + bin}, &out)
	out.Reset()
	if code := run([]string{"finish"}, l, nil, &out); code != exitUnsupported || !strings.Contains(out.String(), "dsh --version failed") || !strings.Contains(out.String(), "cannot find module") {
		t.Fatalf("exit %d: %s", code, out.String())
	}
}

func TestFinishWithoutCaptureIsAnError(t *testing.T) {
	l, _ := testLayout(t)
	var out bytes.Buffer
	if code := run([]string{"finish"}, l, nil, &out); code != exitFailed || !strings.Contains(out.String(), "se-runtime capture") {
		t.Fatalf("exit %d: %s", code, out.String())
	}
}

func TestListenAnswersEveryPath(t *testing.T) {
	for _, path := range []string{"/", "/health", "/anything"} {
		rec := httptest.NewRecorder()
		listener().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, path, nil))
		if rec.Code != http.StatusOK {
			t.Errorf("%s: %d", path, rec.Code)
		}
	}
	for _, bad := range [][]string{{"listen"}, {"listen", "0"}, {"listen", "65536"}, {"listen", "x"}, {"listen", "1", "2"}, {}, {"other"}} {
		var out bytes.Buffer
		if code := run(bad, layout{}, nil, &out); code != exitUsage {
			t.Errorf("%v: exit %d", bad, code)
		}
	}
}
