# se-runtime

Static Linux helper for task images and member sandboxes. Build with
`CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -o se-runtime .`.
Run `go test ./...` here. The Python package does not install this binary.

During image construction, run `capture [NAME...]` as the task user, then
`finish` as root. At sandbox startup run `listen PORT` for readiness.
Keep the existing startup aliases for images that still use them.
