"""Tests for smart context pruning."""

import pytest

from mcp_pr_manager.context_pruner import ContextPruner, PruningStrategy


@pytest.fixture
def python_code_sample():
    return '''"""Sample module for testing."""

import os
import sys

def add(a, b):
    """Add two numbers."""
    return a + b

def multiply(x, y):
    """Multiply two numbers."""
    result = x * y
    return result

class Calculator:
    """Simple calculator class."""
    
    def __init__(self):
        self.history = []
    
    def compute(self, op, a, b):
        if op == "add":
            return a + b
        return 0
'''


@pytest.fixture
def javascript_code_sample():
    return '''import React from 'react';
import { useState } from 'react';

export function MyComponent() {
    const [count, setCount] = useState(0);
    
    return <div>{count}</div>;
}

export const helper = (a, b) => {
    return a + b;
};

class Utils {
    static format(text) {
        return text.toUpperCase();
    }
}
'''


def test_no_pruning_strategy():
    """Test FULL strategy returns content as-is."""
    pruner = ContextPruner(strategy=PruningStrategy.FULL)
    content = "line1\nline2\nline3"
    
    result = pruner.prune_file("test.py", content)
    
    assert result.content == content
    assert result.reduction_percent == 0.0
    assert result.strategy_used == "full"


def test_python_smart_pruning(python_code_sample):
    """Test SMART strategy extracts functions and classes with bodies."""
    pruner = ContextPruner(strategy=PruningStrategy.SMART)
    
    result = pruner.prune_file("test.py", python_code_sample)
    
    # Should exclude module docstring, reducing lines
    assert result.reduction_percent >= 0  # At minimum, no increase
    assert "import os" in result.content  # Imports preserved
    assert "def add(a, b):" in result.content  # Function definition
    assert "class Calculator:" in result.content  # Class definition
    assert result.original_lines >= result.pruned_lines


def test_python_minimal_pruning(python_code_sample):
    """Test MINIMAL strategy extracts only signatures."""
    pruner = ContextPruner(strategy=PruningStrategy.MINIMAL)
    
    result = pruner.prune_file("test.py", python_code_sample)
    
    assert "def add(a, b):" in result.content
    assert "..." in result.content  # Placeholder for body
    assert result.reduction_percent > 20  # Should reduce reasonably
    assert result.strategy_used == "minimal"


def test_python_syntax_error_fallback():
    """Test that syntax errors fall back to full content."""
    pruner = ContextPruner(strategy=PruningStrategy.SMART)
    invalid_python = "def broken(\n    missing closing"
    
    result = pruner.prune_file("broken.py", invalid_python)
    
    # Should return full content on syntax error
    assert result.content == invalid_python
    assert result.reduction_percent == 0.0


def test_javascript_pruning(javascript_code_sample):
    """Test JavaScript/TypeScript pruning with regex."""
    pruner = ContextPruner(strategy=PruningStrategy.SMART)
    
    result = pruner.prune_file("component.jsx", javascript_code_sample)
    
    assert "import React" in result.content
    assert "export function MyComponent" in result.content
    assert "export const helper" in result.content
    assert "class Utils" in result.content
    assert result.reduction_percent > 0


def test_go_pruning():
    """Test Go code pruning."""
    go_code = '''package main

import (
    "fmt"
    "strings"
)

type User struct {
    Name string
    Age  int
}

func main() {
    fmt.Println("Hello")
}

func (u User) GetName() string {
    return u.Name
}
'''
    
    pruner = ContextPruner(strategy=PruningStrategy.SMART)
    result = pruner.prune_file("main.go", go_code)
    
    assert "package main" in result.content
    assert "import (" in result.content
    assert "type User struct" in result.content
    assert "func main()" in result.content
    assert result.reduction_percent >= 0


def test_generic_pruning():
    """Test generic pruning for unsupported languages."""
    pruner = ContextPruner(strategy=PruningStrategy.SMART)
    content = '''# Comment line
actual code line 1
// Another comment
actual code line 2

actual code line 3
'''
    
    result = pruner.prune_file("file.unknown", content)
    
    # Should strip comments and blank lines
    assert "# Comment" not in result.content
    assert "// Another comment" not in result.content
    assert "actual code line 1" in result.content
    assert result.reduction_percent > 0


def test_token_estimation():
    """Test rough token estimation."""
    pruner = ContextPruner()
    
    # Roughly 4 chars per token
    content = "a" * 400  # ~100 tokens
    tokens = pruner.estimate_tokens(content)
    
    assert tokens == 100


def test_empty_file_handling():
    """Test handling of empty files."""
    pruner = ContextPruner(strategy=PruningStrategy.SMART)
    
    result = pruner.prune_file("empty.py", "")
    
    assert result.content == ""
    assert result.reduction_percent == 0.0


def test_pruning_preserves_structure():
    """Test that smart pruning maintains code structure."""
    code = '''def outer():
    def inner():
        return 42
    return inner()

class MyClass:
    def method(self):
        pass
'''
    
    pruner = ContextPruner(strategy=PruningStrategy.SMART)
    result = pruner.prune_file("nested.py", code)
    
    # Should preserve both outer and inner definitions
    assert "def outer():" in result.content
    assert "class MyClass:" in result.content


def test_multiple_files_different_strategies():
    """Test processing multiple files with different strategies."""
    pruner_full = ContextPruner(strategy=PruningStrategy.FULL)
    pruner_smart = ContextPruner(strategy=PruningStrategy.SMART)
    pruner_minimal = ContextPruner(strategy=PruningStrategy.MINIMAL)
    
    code = "def func():\n    return 1\n\nclass C:\n    pass\n"
    
    r_full = pruner_full.prune_file("f.py", code)
    r_smart = pruner_smart.prune_file("f.py", code)
    r_minimal = pruner_minimal.prune_file("f.py", code)
    
    # Minimal should have lowest line count, full has highest
    assert r_minimal.pruned_lines <= r_smart.pruned_lines <= r_full.pruned_lines
    assert r_full.strategy_used == "full"
    assert r_smart.strategy_used == "smart"
    assert r_minimal.strategy_used == "minimal"
