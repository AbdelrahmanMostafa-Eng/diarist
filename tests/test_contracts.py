"""Check the release contracts against the actual parser and CLI."""

import argparse
import json
import shutil
import subprocess
import sys

import pytest
from jsonschema import Draft202012Validator, ValidationError

from diarist.cli import build_parser
from diarist.completion import SHELLS, render
from tests.helpers import REPO, copy_fixture, run_cli


def test_real_envelopes(project, tmp_path):
    schema = json.loads((REPO / "docs/schema/fetch-1.0.json").read_text())
    Draft202012Validator.check_schema(schema)
    validate = Draft202012Validator(schema).validate

    def check(path, *opts):
        result = run_cli("fetch", str(path), *opts)
        assert result.returncode == 0
        data = json.loads(result.stdout)
        validate(data)
        return data

    empty = check(project)
    assert not empty["memories"]
    assert run_cli("record", "Use UTC", "--path", str(project), "--tag", "time").returncode == 0
    page = check(project, "--pretty", "--tag", "time")
    assert check(project, "--format", "compact", "--tag", "time") == page
    check(copy_fixture("schema-1.1", tmp_path / "old"))
    validate(page | {"future": 1})
    for field in ("memories", "schema_version", "project"):
        with pytest.raises(ValidationError):
            validate({k: v for k, v in page.items() if k != field})
    page["memories"][0]["sensitivity"] = "unknown"
    with pytest.raises(ValidationError):
        validate(page)


@pytest.mark.parametrize("shell", SHELLS)
def test_shell(shell):
    parser = build_parser()
    script = render(parser, shell)
    assert run_cli("completion", shell).stdout == script + "\n"
    assert "fetch" in script and "sensitivity" in script and "decision" in script
    assert "context.key" not in script
    if shell == "powershell":
        assert "Register-ArgumentCompleter -Native" in script
    elif shell == "fish":
        assert "complete -c diarist" in script
    elif shell == "zsh":
        assert "compdef _diarist diarist" in script
    else:
        assert "complete -F _diarist diarist" in script
    if sys.platform != "win32" and shell != "powershell" and (exe := shutil.which(shell)):
        subprocess.run([exe, "-n"], input=script.encode(), check=True)


def test_reject_unsafe_literals():
    parser = argparse.ArgumentParser()
    parser.add_subparsers().add_parser("bad;command")
    with pytest.raises(ValueError):
        render(parser, "bash")
