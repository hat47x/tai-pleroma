// Command harness-adapter runs one pinned Task through one or more registered
// harness adapters and writes a pilot report.
//
// The report is an observation record. It contains no PASS verdict, because no
// observation in this package can qualify a harness: a session id, a tool
// status and a process exit code are recorded separately from product
// acceptance, permission and effect.
//
// Usage:
//
//	harness-adapter -task task.json -out report.json [-adapters dsh-headless,direct-control]
//
// With -real, the command performs real connections to external harnesses.
// Without it, only adapters that need no external process are run and the
// report marks the rest not-run/ineligible. There is no mode that fakes a
// connection.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"time"

	"github.com/hat47x/tai-pleroma/integrations/harness-adapter"
)

func main() {
	var (
		taskPath     = flag.String("task", "", "path to a Task JSON file")
		outPath      = flag.String("out", "", "path to write the pilot report JSON")
		names        = flag.String("adapters", "direct-control", "comma-separated adapter names")
		real         = flag.Bool("real", false, "allow real connections to external harnesses")
		replaceEnv   = flag.Bool("replace-env", false, "use only explicitly selected parent environment variables; requires one adapter")
		passEnv      = flag.String("pass-env", "", "comma-separated environment variable names (not values); requires -replace-env")
		timeout      = flag.Duration("timeout", 20*time.Minute, "overall timeout")
		dshProf      = flag.String("dsh-profile", "headless", "DSH profile to boot")
		dshCLI       = flag.String("dsh-cli", "dsh", "DSH executable")
		dshMode      = flag.String("dsh-permission-mode", "", "DSH --permission-mode (empty: harness default)")
		dshAppr      = flag.String("dsh-approval-policy", "", "DSH --approval-policy")
		dshDirs      = flag.String("dsh-add-dir", "", "comma-separated --add-dir values")
		dshPatch     = flag.String("dsh-patch", "", "comma-separated --patch overlays")
		codexCLI     = flag.String("codex-cli", "codex", "Codex CLI executable for codex-exec")
		codexVersion = flag.String("codex-version", "", "exact output of codex --version; empty permits unqualified version")
		ccCLI        = flag.String("claude-cli", "claude", "Claude Code executable")
		ccTools      = flag.String("claude-tools", "", "Claude Code --tools value")
		ccMode       = flag.String("claude-permission-mode", "", "Claude Code --permission-mode")
		ccPrompt     = flag.String("claude-permission-prompts", "none", "Claude Code --permission-prompts")
		ccDirs       = flag.String("claude-add-dir", "", "comma-separated --add-dir values")
		ccMCP        = flag.String("claude-mcp-config", "", "comma-separated --mcp-config values")
	)
	flag.Parse()

	if *taskPath == "" {
		fmt.Fprintln(os.Stderr, "harness-adapter: -task is required")
		os.Exit(2)
	}
	raw, err := os.ReadFile(*taskPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "harness-adapter: read task: %v\n", err)
		os.Exit(2)
	}
	var task harnessadapter.Task
	if err := json.Unmarshal(raw, &task); err != nil {
		fmt.Fprintf(os.Stderr, "harness-adapter: parse task: %v\n", err)
		os.Exit(2)
	}

	ctx, cancel := context.WithTimeout(context.Background(), *timeout)
	defer cancel()

	selected := splitList(*names)
	env, err := selectedEnvironment(*replaceEnv, *passEnv, selected, runtime.GOOS, os.LookupEnv)
	if err != nil {
		fmt.Fprintln(os.Stderr, "harness-adapter:", err)
		os.Exit(2)
	}
	if *replaceEnv {
		if err := validateExplicitExecutables(selected[0], *dshCLI, *codexCLI, *ccCLI, task); err != nil {
			fmt.Fprintln(os.Stderr, "harness-adapter:", err)
			os.Exit(2)
		}
	}
	runner := harnessadapter.ProcessRunner{Environment: env}
	reg := harnessadapter.NewRegistry()
	// The legacy pilot always includes the control arm. Explicit environment
	// mode runs exactly one arm so credentials cannot be shared implicitly.
	if !*replaceEnv || selected[0] == "direct-control" {
		a := harnessadapter.NewDirectControlAdapter()
		a.Runner = runner
		reg.Register(a)
	}
	for _, name := range selected {
		if name == "direct-control" {
			continue
		}
		if !*real {
			if *replaceEnv {
				fmt.Fprintln(os.Stderr, "harness-adapter: explicit external arm requires -real")
				os.Exit(2)
			}
			fmt.Fprintf(os.Stderr, "harness-adapter: adapter %q needs a real connection; rerun with -real\n", name)
			continue
		}
		switch name {
		case "dsh-headless":
			a := harnessadapter.NewDSHHeadlessAdapter(*dshProf, task.WorkDirHint())
			a.Runner = runner
			a.CLI = *dshCLI
			a.PermissionMode = *dshMode
			a.ApprovalPolicy = *dshAppr
			a.AddDirs = splitList(*dshDirs)
			a.PatchFiles = splitList(*dshPatch)
			reg.Register(a)
		case "codex-exec":
			a := harnessadapter.NewCodexExecAdapter(task.WorkDirHint())
			a.Runner = runner
			a.CLI = *codexCLI
			a.ExpectedVersion = *codexVersion
			reg.Register(a)
		case "claude-code":
			a := harnessadapter.NewClaudeCodeAdapter(task.WorkDirHint())
			a.Runner = runner
			a.CLI = *ccCLI
			a.Tools = *ccTools
			a.PermissionMode = *ccMode
			a.PermissionPrompts = *ccPrompt
			a.AddDirs = splitList(*ccDirs)
			a.MCPConfigs = splitList(*ccMCP)
			reg.Register(a)
		default:
			fmt.Fprintf(os.Stderr, "harness-adapter: unknown adapter %q\n", name)
			os.Exit(2)
		}
	}

	adapters := make([]harnessadapter.Adapter, 0, len(reg.Names()))
	for _, name := range reg.Names() {
		a, ok := reg.Get(name)
		if !ok {
			continue
		}
		adapters = append(adapters, a)
	}
	rep := harnessadapter.Pilot(ctx, adapters, task, nil)
	fmt.Print(rep.Summary())
	if *outPath != "" {
		b, err := rep.JSON()
		if err != nil {
			fmt.Fprintf(os.Stderr, "harness-adapter: marshal report: %v\n", err)
			os.Exit(1)
		}
		if err := os.WriteFile(*outPath, b, 0o644); err != nil {
			fmt.Fprintf(os.Stderr, "harness-adapter: write report: %v\n", err)
			os.Exit(1)
		}
	}
	// A report is an observation, so the process exit is not a verdict either.
	// It is non-zero only when the report could not be produced.
}

// splitList parses a comma-separated flag value.
func splitList(v string) []string {
	var out []string
	for _, p := range strings.Split(v, ",") {
		p = strings.TrimSpace(p)
		if p != "" {
			out = append(out, p)
		}
	}
	return out
}

// selectedEnvironment resolves names once in the parent. Neither values nor
// the requested names are written into errors or the pilot report by this helper.
func selectedEnvironment(replace bool, names string, adapters []string, goos string, lookup func(string) (string, bool)) ([]string, error) {
	if !replace {
		if names != "" {
			return nil, fmt.Errorf("-pass-env requires -replace-env")
		}
		return nil, nil
	}
	if len(adapters) != 1 {
		return nil, fmt.Errorf("-replace-env requires exactly one adapter")
	}
	env := []string{}
	if names == "" {
		return env, nil
	}
	seen := map[string]bool{}
	for _, raw := range strings.Split(names, ",") {
		name := strings.TrimSpace(raw)
		if name == "" || strings.ContainsAny(name, "=\x00") {
			return nil, fmt.Errorf("invalid environment variable name")
		}
		key := name
		if goos == "windows" {
			key = strings.ToLower(name)
		}
		if seen[key] {
			return nil, fmt.Errorf("duplicate environment variable name")
		}
		seen[key] = true
		value, ok := lookup(name)
		if !ok {
			return nil, fmt.Errorf("a requested environment variable is not set")
		}
		env = append(env, name+"="+value)
	}
	return env, nil
}

// Validate before Probe, so a bare executable name cannot trigger a probe
// through the parent's PATH. Product CLI commands are checked before any
// direct-control tool runs. Absolute paths do not attest binary identity.
func validateExplicitExecutables(adapter, dsh, codex, claude string, task harnessadapter.Task) error {
	switch adapter {
	case "direct-control":
		for _, tool := range task.Tools {
			if len(tool.Command) > 0 && !filepath.IsAbs(tool.Command[0]) {
				return fmt.Errorf("explicit environment requires absolute product executable paths")
			}
		}
		return nil
	case "dsh-headless":
		if filepath.IsAbs(dsh) {
			return nil
		}
	case "codex-exec":
		if filepath.IsAbs(codex) {
			return nil
		}
	case "claude-code":
		if filepath.IsAbs(claude) {
			return nil
		}
	default:
		return fmt.Errorf("unknown adapter in explicit environment mode")
	}
	return fmt.Errorf("explicit environment requires an absolute harness executable path")
}
