package main

import (
	"reflect"
	"strings"
	"testing"
)

func TestSelectedEnvironment(t *testing.T) {
	lookup := func(name string) (string, bool) {
		value, ok := map[string]string{"PUBLIC": "visible", "EMPTY": "", "OTHER": "synthetic-hidden"}[name]
		return value, ok
	}
	for _, tc := range []struct {
		name     string
		replace  bool
		names    string
		adapters []string
		want     []string
		fail     bool
	}{
		{"legacy", false, "", nil, nil, false},
		{"explicit-empty", true, "", []string{"dsh-headless"}, []string{}, false},
		{"selected", true, "PUBLIC,EMPTY", []string{"dsh-headless"}, []string{"PUBLIC=visible", "EMPTY="}, false},
		{"missing", true, "UNKNOWN", []string{"dsh-headless"}, nil, true},
		{"duplicate", true, "PUBLIC,PUBLIC", []string{"dsh-headless"}, nil, true},
		{"literal-value", true, "PUBLIC=secret", []string{"dsh-headless"}, nil, true},
		{"empty-name", true, "PUBLIC,", []string{"dsh-headless"}, nil, true},
		{"multiple-arms", true, "PUBLIC", []string{"dsh-headless", "direct-control"}, nil, true},
		{"no-arm", true, "PUBLIC", nil, nil, true},
		{"no-opt-in", false, "PUBLIC", []string{"dsh-headless"}, nil, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			got, err := selectedEnvironment(tc.replace, tc.names, tc.adapters, lookup)
			if (err != nil) != tc.fail || !reflect.DeepEqual(got, tc.want) {
				t.Fatal("unexpected environment selection outcome")
			}
			if err != nil && strings.Contains(err.Error(), "secret") {
				t.Fatal("environment value appeared in diagnostic")
			}
		})
	}
}
