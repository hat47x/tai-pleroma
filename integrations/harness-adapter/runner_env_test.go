package harnessadapter

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestProcessRunnerEnvironment(t *testing.T) {
	t.Setenv("YIC_TEST_PARENT_ONLY", "synthetic-parent")
	t.Setenv("YIC_TEST_PUBLIC", "parent-public")
	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	for _, tc := range []struct {
		name    string
		replace bool
		env     []string
		want    string
	}{
		{"inherit", false, nil, "parent=true public=parent-public"},
		{"extend", false, []string{"YIC_TEST_PUBLIC=child-public"}, "parent=true public=child-public"},
		{"replace", true, []string{"YIC_TEST_PUBLIC=child-public"}, "parent=false public=child-public"},
		{"replace-empty", true, nil, "parent=false public="},
	} {
		t.Run(tc.name, func(t *testing.T) {
			got, err := (ProcessRunner{}).Exec(context.Background(), ExecSpec{Argv: []string{exe, "-test.run=^TestProcessRunnerEnvironmentChild$", "--", "yic-env-probe"}, Env: tc.env, ReplaceEnv: tc.replace})
			if err != nil || got.ExitCode != 0 || got.LaunchError != "" {
				t.Fatalf("child execution failed: exit=%d err=%v launch=%s", got.ExitCode, err, got.LaunchError)
			}
			if strings.TrimSpace(string(got.Stdout)) != tc.want {
				t.Fatal("child environment did not match expected synthetic values")
			}
		})
	}
}

func TestProcessRunnerEnvironmentChild(t *testing.T) {
	if len(os.Args) == 0 || os.Args[len(os.Args)-1] != "yic-env-probe" {
		return
	}
	_, present := os.LookupEnv("YIC_TEST_PARENT_ONLY")
	output := "parent=false public="
	if present {
		output = "parent=true public="
	}
	os.Stdout.WriteString(output + os.Getenv("YIC_TEST_PUBLIC"))
	os.Exit(0)
}

func TestProcessRunnerConfiguredEnvironment(t *testing.T) {
	t.Setenv("YIC_TEST_PARENT_ONLY", "synthetic-parent")
	t.Setenv("YIC_TEST_PUBLIC", "parent-public")
	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	runner := ProcessRunner{Environment: []string{"YIC_TEST_PUBLIC=selected-public"}}
	for _, label := range []string{"probe", "run"} {
		t.Run(label, func(t *testing.T) {
			got, err := runner.Exec(context.Background(), ExecSpec{Argv: []string{exe, "-test.run=^TestProcessRunnerEnvironmentChild$", "--", "yic-env-probe"}})
			if err != nil || got.ExitCode != 0 || strings.TrimSpace(string(got.Stdout)) != "parent=false public=selected-public" {
				t.Fatal("configured environment was not applied")
			}
		})
	}
	for _, spec := range []ExecSpec{
		{Argv: []string{exe}, Env: []string{"YIC_TEST_PARENT_ONLY=unexpected"}},
		{Argv: []string{exe}, ReplaceEnv: true},
	} {
		if _, err := runner.Exec(context.Background(), spec); err == nil {
			t.Fatal("conflicting environment was not rejected")
		}
	}
}

func TestExecSpecJSONOmitsEnvironmentValues(t *testing.T) {
	spec := ExecSpec{Argv: []string{"synthetic-executable"}, Env: []string{"YIC_PRIVATE=synthetic-secret"}, ReplaceEnv: true}
	data, err := json.Marshal(spec)
	if err != nil {
		t.Fatal(err)
	}
	var fields map[string]json.RawMessage
	if err := json.Unmarshal(data, &fields); err != nil {
		t.Fatal(err)
	}
	if _, ok := fields["env"]; ok || strings.Contains(string(data), "synthetic-secret") {
		t.Fatal("environment values must not be serialized")
	}
	if string(fields["replaceEnv"]) != "true" {
		t.Fatal("non-secret mode was not preserved")
	}
}

func TestProcessRunnerExplicitExecutablePath(t *testing.T) {
	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	for _, candidate := range []string{filepath.Base(exe), "." + string(os.PathSeparator) + filepath.Base(exe)} {
		spec := ExecSpec{Argv: []string{candidate}, ReplaceEnv: true}
		if _, err := (ProcessRunner{}).Exec(context.Background(), spec); err == nil || !strings.Contains(err.Error(), "absolute executable path") {
			t.Fatal("relative executable was not rejected before launch")
		}
	}
	runner := ProcessRunner{Environment: []string{}}
	if _, err := runner.Exec(context.Background(), ExecSpec{Argv: []string{filepath.Base(exe)}}); err == nil {
		t.Fatal("runner-level environment selection bypassed executable validation")
	}
	got, err := runner.Exec(context.Background(), ExecSpec{Argv: []string{exe, "-test.run=^TestProcessRunnerEnvironmentChild$", "--", "yic-env-probe"}})
	if err != nil || got.ExitCode != 0 || strings.TrimSpace(string(got.Stdout)) != "parent=false public=" {
		t.Fatal("absolute executable failed in explicit environment")
	}
}
