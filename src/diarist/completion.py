"""Static completions drawn exclusively from the parser."""

from __future__ import annotations

import argparse
import re

SHELLS = ("bash", "zsh", "fish", "powershell")


def candidates(parser: argparse.ArgumentParser) -> dict[str, str]:
    subs = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    commands = {"": [*subs.choices, "--version", "--help"]}
    for name, command in subs.choices.items():
        words = []
        for action in command._actions:
            words.extend(action.option_strings)
            if action.choices:
                words.extend(action.choices)
        commands[name] = words
    # Never treat arbitrary help, user data or shell punctuation as code.
    if any(not re.fullmatch("[a-z0-9-]+", w) for group in commands.values() for w in group):
        raise ValueError("Unsafe completion literal")
    return {key: " ".join(dict.fromkeys(words)) for key, words in commands.items()}


def render(parser: argparse.ArgumentParser, shell: str) -> str:
    choices = candidates(parser)
    root = choices.pop("")
    if shell == "fish":
        lines = [f"complete -c diarist -f -n '__fish_use_subcommand' -a '{root}'"]
        for key, words in choices.items():
            test = f"__fish_seen_subcommand_from {key}"
            for word in words.split():
                opt = (
                    "-l " + word[2:]
                    if word.startswith("--")
                    else "-s h"
                    if word == "-h"
                    else "-a " + word
                )
                lines.append(f"complete -c diarist -n '{test}' {opt}")
        return "\n".join(lines)
    if shell == "powershell":
        table = "\n".join(f"    '{k}' = '{v}'" for k, v in choices.items())
        return (
            """Register-ArgumentCompleter -Native -CommandName diarist -ScriptBlock {
  param($wordToComplete, $commandAst, $cursorPosition)
  $options = @{
"""
            + table
            + """
  }
  $words = '"""
            + root
            + """'
  if ($commandAst.CommandElements.Count -gt 1) {
    $name = $commandAst.CommandElements[1].Extent.Text
    if ($options.ContainsKey($name)) { $words = $options[$name] }
  }
  $words.Split(' ') | Where-Object { $_.StartsWith($wordToComplete) }
}"""
        )
    zsh = shell == "zsh"
    selector = "${words[2]}" if zsh else "${COMP_WORDS[1]}"
    cases = "\n".join(f"    {key}) opts='{words}' ;;" for key, words in choices.items())
    finish = (
        """  compadd -- ${=opts}
}
compdef _diarist diarist"""
        if zsh
        else """  COMPREPLY=()
  local candidate
  for candidate in $opts; do
    if [[ $candidate == "${COMP_WORDS[COMP_CWORD]}"* ]]; then
      COMPREPLY+=("$candidate")
    fi
  done
}
complete -F _diarist diarist"""
    )
    return f"""_diarist() {{
  local opts='{root}'
  case "{selector}" in
{cases}
  esac
{finish}"""
