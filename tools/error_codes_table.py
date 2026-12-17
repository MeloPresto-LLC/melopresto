#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Print the table of every `melo-api` error code.

The list of codes, their fields and the sentence saying when the Kernel gives
each one come from `ApiErrorCode::all()`, through
`cargo run -q -p melo-api --example error_codes`, so a code cannot exist
without appearing in the table. The message is written at each site that gives
the code (a core crate's `Display` arm or a `melo-api` call of `api_error!`),
so this tool reads the sources: it finds each site in `melo-api`, and where
the site passes on a core error's sentence it finds the core crate's `Display`
(or `detail`) arm for the same variant. A template it cannot determine is
printed as "(not determined)" and counted in the summary.

Usage: tools/error_codes_table.py [--output PATH]
       tools/error_codes_table.py --check-corpus CORPUS_RUN.txt
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKSPACE = ROOT / "Libraries" / "melo"
API_SRC = WORKSPACE / "crates" / "melo-api" / "src"
# The Score bridge crate gives two staff codes itself, where a conventional
# key number becomes a MIDI key (`KERN-013`, owner decision 3a of 2026-11-20).
BRIDGE_SRC = WORKSPACE / "crates" / "melo-musescore-bridge" / "src"
CORE_CRATES = WORKSPACE / "crates"

AREAS = [
    ("json", "JSON replies", "a reply the Kernel cannot write as JSON"),
    ("layout", "Instrument layout", "the staff guide, the instrument pane and touches on it"),
    ("staff", "Staff", "staff reading, placement, key changes and the MusicXML staff-state"),
    ("sound", "Sound", "MeloPresto Sounds, bodies, temperament files and the sound-production component (`ModalEngine`)"),
    ("tuning", "Tuning", "the tuning numbers, the Tone Diamond, the Blue Axis, just-intonation tables and stated tuning states"),
    ("realtime", "Real-time export", "the real-time export, tuning snapshots, conformance vectors and the platform dispatch session"),
    ("midi", "MIDI", "the MIDI codecs and the MIDI-CI (MIDI Capability Inquiry) session"),
    ("osc", "OSC", "the OSC (Open Sound Control) codecs"),
    ("theory", "Theory", "note classes, notes, octaves, scales and isotone lanes"),
    ("labels", "Labels", "note-label packs and pronunciations"),
    ("chord", "Chord", "chord evidence and chord bass (coarse codes until `melo-chord`'s own task)"),
    ("song", "Song", "songs, song sources and song import (coarse codes for `melo-song` until its own task)"),
    ("musicxml", "MusicXML", "MusicXML reading"),
]


def load_codes() -> list[dict]:
    output = subprocess.run(
        ["cargo", "run", "-q", "-p", "melo-api", "--example", "error_codes"],
        cwd=WORKSPACE,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [json.loads(line) for line in output.splitlines() if line.strip()]


def balanced(text: str, start: int) -> int:
    """Index just past the parenthesis that closes the one at `start`."""
    depth = 0
    index = start
    in_string = False
    while index < len(text):
        char = text[index]
        if in_string:
            if char == "\\":
                index += 2
                continue
            if char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return len(text)


def split_top(text: str, separator: str) -> list[str]:
    parts, depth, current, in_string, index = [], 0, "", False, 0
    while index < len(text):
        char = text[index]
        if in_string:
            current += char
            if char == "\\" and index + 1 < len(text):
                current += text[index + 1]
                index += 2
                continue
            if char == '"':
                in_string = False
        elif char == '"':
            in_string = True
            current += char
        elif char in "([{":
            depth += 1
            current += char
        elif char in ")]}":
            depth -= 1
            current += char
        elif char == separator and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
        index += 1
    parts.append(current)
    return [part.strip() for part in parts]


STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')


def unescape(literal: str) -> str:
    literal = re.sub(r"\\\n\s*", "", literal)
    return literal.replace('\\"', '"').replace("\\\\", "\\").replace("\\n", " ")


def render_format(arguments: list[str]) -> str | None:
    """`format!`/`write!` arguments as a template: positional `{}` become `{argument}`."""
    match = STRING.match(arguments[0]) if arguments else None
    if not match:
        return None
    template = unescape(match.group(1))
    rest = arguments[1:]
    position = 0

    def fill(found: re.Match) -> str:
        nonlocal position
        inner = found.group(1)
        if inner == "" or inner.startswith(":"):
            name = rest[position] if position < len(rest) else "?"
            position += 1
            return "{" + name + "}"
        return "{" + inner.split(":")[0] + "}"

    return re.sub(r"(?<!\{)\{([^{}]*)\}(?!\})", fill, template).replace("{{", "{").replace("}}", "}")


def resolve_literal(expression: str, file_text: str) -> str | None:
    expression = expression.strip()
    if expression.startswith('"'):
        match = STRING.match(expression)
        return unescape(match.group(1)) if match else None
    for macro in ("format!(", "std::format!("):
        if expression.startswith(macro):
            inner = expression[len(macro): balanced(expression, len(macro) - 1) - 1]
            return render_format(split_top(inner, ","))
    if re.fullmatch(r"[A-Z][A-Z0-9_]*", expression):
        found = re.search(r"const\s+" + expression + r"\s*:\s*&(?:'static\s+)?str\s*=\s*", file_text)
        if found:
            match = STRING.match(file_text, found.end())
            if match:
                return unescape(match.group(1))
    return None


CORE_FILES = sorted(
    path for path in CORE_CRATES.rglob("*.rs")
    if "melo-api" not in path.parts and "target" not in path.parts and "tests" not in path.parts
)
CORE_TEXT = {path: path.read_text() for path in CORE_FILES}


def core_sentence(enum: str | None, variant: str, strict: bool = False) -> str | None:
    """The first sentence a core crate's `Display`/`detail` arm for `variant` writes."""
    sentences = core_sentences(enum, variant, strict)
    return sentences[0] if sentences else None


def core_sentences(enum: str | None, variant: str, strict: bool = False) -> list[str]:
    """Every sentence a core crate's `Display`/`detail` writes for `variant`, one per arm.

    A variant can have several arms (for example one per value of a flag it
    carries); each arm's sentence is a template of the code the variant maps to.
    """
    found: list[str] = []
    files = list(CORE_TEXT.items())
    if enum:
        preferred = [item for item in files if re.search(r"\b(?:enum|struct)\s+" + enum + r"\b", item[1])]
        if preferred:
            files = preferred
        elif strict:
            return found
    for _path, text in files:
        for impl in re.finditer(r"impl[^{\n]*(?:Display\s+for|fn\s+detail)[^{\n]*\{|fn\s+detail\s*\([^)]*\)[^{]*\{", text):
            block = text[impl.end(): balanced(text, impl.end() - 1)]
            if enum and "Display" in impl.group(0) and not re.search(r"\b" + enum + r"\b", impl.group(0)):
                continue
            if strict and "Display" not in impl.group(0):
                continue
            for arm in re.finditer(r"(?:^|[\s|(])(?:[A-Za-z_]+::)?" + variant + r"\b[^=]*?=>\s*", block):
                sentence = arm_sentence(text, block[arm.end():])
                if sentence is not None and sentence not in found:
                    found.append(sentence)
        if found:
            break
    return found


def arm_sentence(text: str, body: str) -> str | None:
    """The sentence one `Display`/`detail` match arm writes; `body` starts after its `=>`."""
    literal_match = STRING.search(body[:600])
    next_arm = re.search(r"\n\s*(?:[A-Z][A-Za-z]*::)?[A-Z][A-Za-z0-9]*\s*(?:\{[^}]*\}|\([^)]*\))?\s*=>", body)
    if literal_match and (not next_arm or literal_match.start() < next_arm.start()):
        start = literal_match.start()
        head = body[:start]
        for macro in ("write!(", "format!("):
            position = head.rfind(macro)
            if position != -1 and "\n" not in head[position:].strip("\n"):
                inner = body[position + len(macro): balanced(body, position + len(macro) - 1) - 1]
                parts = split_top(inner, ",")
                if macro == "write!(":
                    parts = parts[1:]
                rendered = render_format(parts)
                if rendered:
                    return rendered
        return unescape(literal_match.group(1))
    helper = re.match(r"([a-z_][a-z0-9_]*)\(f\s*,", body)
    if helper:
        found_fn = re.search(r"\bfn\s+" + helper.group(1) + r"\s*\(", text)
        if found_fn:
            fn_body = text[found_fn.end():]
            fn_body = fn_body[fn_body.index("{"):]
            fn_body = fn_body[: balanced(fn_body, 0)]
            write = re.search(r"write!\(", fn_body)
            if write:
                inner = fn_body[write.end(): balanced(fn_body, write.end() - 1) - 1]
                rendered = render_format(split_top(inner, ",")[1:])
                if rendered:
                    return rendered
    delegated = re.match(r"(?:error|inner|reason|e)\.(?:fmt\(f\)|detail\(\))", body)
    if delegated:
        return "(the inner error's sentence)"
    return None


def enclosing_arm(text: str, position: int) -> tuple[str | None, str | None]:
    """The `Prefix::Variant` of the match arm a site sits in."""
    window = text[max(0, position - 1500): position]
    arms = list(re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)::([A-Z][A-Za-z0-9_]*)\s*(?:\{[^}]*\}|\([^)]*\))?\s*(?:\|[^=]*)?=>", window))
    if not arms:
        return None, None
    last = arms[-1]
    between = window[last.end():]
    if between.count("=>") or re.search(r"\n\s*\}\s*\n\s*\n", between):
        return None, None
    return last.group(1), last.group(2)


def alias_target(text: str, prefix: str, position: int | None = None) -> str:
    """The type a `use X as Prefix;` names: the nearest one before `position`."""
    before = text if position is None else text[:position]
    found = list(re.finditer(r"use\s+[A-Za-z0-9_:]*?([A-Za-z0-9_]+)\s+as\s+" + prefix + r"\s*;", before))
    if not found and position is not None:
        found = list(re.finditer(r"use\s+[A-Za-z0-9_:]*?([A-Za-z0-9_]+)\s+as\s+" + prefix + r"\s*;", text))
    return found[-1].group(1) if found else prefix


def from_type(text: str, position: int) -> str | None:
    impls = list(re.finditer(r"impl\s+From<([A-Za-z0-9_:<>]+)>\s+for\s+ApiError", text[:position]))
    return impls[-1].group(1).split("::")[-1] if impls else None


PASSED_ON = re.compile(r"^(?:message|message\.clone\(\)|error\.to_string\(\)|e\.to_string\(\)|detail\.clone\(\)|message\.to_string\(\))$")


def enclosing_fn(text: str, position: int) -> re.Match | None:
    found = list(re.finditer(r"\bfn\s+([a-z_][a-z0-9_]*)\s*(?:<[^>]*>)?\s*\(", text[:position]))
    return found[-1] if found else None


def fn_parameters(text: str, fn_match: re.Match) -> list[str]:
    open_paren = fn_match.end() - 1
    inner = text[open_paren + 1: balanced(text, open_paren) - 1]
    while re.search(r"<[^<>]*>", inner):
        inner = re.sub(r"<[^<>]*>", "", inner)
    names = []
    for part in split_top(inner, ","):
        name = part.split(":")[0].strip().lstrip("&").replace("mut ", "").strip()
        if name and name != "self":
            names.append(name)
    return names


def local_binding(text: str, position: int, name: str) -> tuple[int, str] | None:
    """The expression of the nearest `let name = ...;` before `position` in the same function."""
    start = enclosing_fn(text, position)
    window_start = start.start() if start else max(0, position - 3000)
    found = list(re.finditer(r"\blet\s+" + name + r"\s*(?::[^=]+)?=\s*", text[window_start:position]))
    if not found:
        return None
    begin = window_start + found[-1].end()
    depth, index, in_string = 0, begin, False
    while index < len(text):
        char = text[index]
        if in_string:
            if char == "\\":
                index += 2
                continue
            if char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == ";" and depth == 0:
            break
        index += 1
    expression = text[begin:index].strip()
    if expression.startswith("||"):
        expression = expression[2:].strip()
    return begin, expression


PARSER_TYPES = ("serde_json::Error", "roxmltree::Error")


def resolve(text: str, position: int, expression: str, fields: str = "", depth: int = 0) -> list[str | None]:
    expression = expression.strip()
    if depth > 4 or not expression:
        return [None]
    if re.fullmatch(r"diagnostic\.message\.clone\(\)", expression):
        return ["(the MeloPresto Sound check's own sentence for the value at `path`; `melo-sound` writes one per checked value)"]
    plain = re.sub(r"\.(?:into|to_string|to_owned)\(\)$", "", expression)
    literal = resolve_literal(plain, text)
    if literal is not None:
        return [literal]
    bare = re.sub(r"\.(?:clone|to_string|into)\(\)$|\(\)$", "", expression)
    if re.fullmatch(r"[a-z_][a-z0-9_]*", bare) and re.search(r"\bdetail\s*:\s*" + bare + r"\b", fields):
        return ["{detail}"]
    if PASSED_ON.match(expression) or re.fullmatch(r"[a-z_][a-z0-9_]*", bare):
        prefix, variant = enclosing_arm(text, position)
        if variant and prefix not in ("ApiErrorCode", "ApiError", "Value", "Some", "None", "Ok", "Err") and bare in ("message", "error", "e", "detail"):
            enum = alias_target(text, prefix, position) if prefix != "Self" else None
            # The message is the `Display` of the error the `From` impl takes;
            # its arm for the variant wins over the inner enum's own `Display`.
            outer = from_type(text, position)
            for candidate in ([outer] if outer and outer != enum else []) + [enum]:
                sentences = core_sentences(candidate, variant, strict=candidate == outer and outer != enum)
                if sentences:
                    return list(sentences)
        binding = local_binding(text, position, bare)
        if binding is not None and binding[1] not in ("error.to_string()", "e.to_string()"):
            return resolve(text, binding[0], binding[1], fields, depth + 1)
        fn_match = enclosing_fn(text, position)
        signature = text[fn_match.start(): text.find("{", fn_match.end())] if fn_match else ""
        if binding is not None or bare in ("error", "e"):
            if any(kind in signature for kind in PARSER_TYPES):
                return ["{parser message}"]
            source = from_type(text, position)
            if source and any(re.search(r"\bstruct\s+" + source + r"\b", core) for core in CORE_TEXT.values()):
                return [core_display_struct(source)]
        if fn_match:
            parameters = fn_parameters(text, fn_match)
            if bare in parameters:
                index = parameters.index(bare)
                results: list[str | None] = []
                for call in re.finditer(r"(?<![a-z0-9_])" + fn_match.group(1) + r"\s*\(", text):
                    if call.start() == fn_match.start() + fn_match.group(0).find(fn_match.group(1)):
                        continue
                    if text[max(0, call.start() - 3): call.start()].endswith("fn "):
                        continue
                    open_paren = call.end() - 1
                    arguments = split_top(text[open_paren + 1: balanced(text, open_paren) - 1], ",")
                    if index < len(arguments):
                        results.extend(resolve(text, call.start(), arguments[index], fields, depth + 1))
                if results:
                    return results
    return [None]


def core_display_struct(name: str) -> str | None:
    for text in CORE_TEXT.values():
        found = re.search(r"impl[^{\n]*Display\s+for\s+" + name + r"\b[^{]*\{", text)
        if found:
            block = text[found.end(): balanced(text, found.end() - 1)]
            write = re.search(r"write!\(", block)
            if write:
                inner = block[write.end(): balanced(block, write.end() - 1) - 1]
                return render_format(split_top(inner, ",")[1:])
            literal = STRING.search(block)
            if literal:
                return unescape(literal.group(1))
    return None


def scan_sites(codes: list[dict]) -> dict[str, list[tuple[str, str | None]]]:
    variants = {code["variant"] for code in codes}
    sites: dict[str, list[tuple[str, str | None]]] = {variant: [] for variant in variants}
    for path in sorted(API_SRC.rglob("*.rs")) + sorted(BRIDGE_SRC.rglob("*.rs")):
        text = path.read_text()
        test_ranges = []
        for marker in re.finditer(r"#\[cfg\(test\)\]\s*mod\s+\w+\s*\{", text):
            test_ranges.append((marker.start(), balanced(text, marker.end() - 1)))

        def in_test(position: int) -> bool:
            return any(start <= position < end for start, end in test_ranges)

        relative = path.relative_to(ROOT).as_posix()
        for found in re.finditer(r"api_error!\(\s*([A-Za-z0-9_]+)\s*,", text):
            if in_test(found.start()):
                continue
            variant = found.group(1)
            if variant not in sites:
                continue
            open_paren = text.index("(", found.start())
            inner = text[open_paren + 1: balanced(text, open_paren) - 1]
            message = split_top(inner.split(";")[0] if ";" in inner else inner, ",")
            expression = ",".join(message[1:]).strip() if len(message) > 1 else ""
            semicolon = split_top(inner, ";")
            expression = ",".join(split_top(semicolon[0], ",")[1:]).strip()
            fields = semicolon[1] if len(semicolon) > 1 else ""
            line = text.count("\n", 0, found.start()) + 1
            for template in dict.fromkeys(resolve(text, found.start(), expression, fields)):
                sites[variant].append((f"{relative}:{line}", template))
        for found in re.finditer(r"ApiErrorCode::([A-Za-z0-9_]+)", text):
            if in_test(found.start()):
                continue
            variant = found.group(1)
            if variant not in sites:
                continue
            call_start = text.rfind("(", 0, found.start())
            call_name = re.search(r"([A-Za-z_][A-Za-z0-9_:]*)\s*$", text[:call_start])
            name = call_name.group(1) if call_name else ""
            arguments = split_top(text[call_start + 1: balanced(text, call_start) - 1], ",")
            line = text.count("\n", 0, found.start()) + 1
            template: str | None = None
            if name.endswith("staff_json_unreadable") and len(arguments) >= 3:
                prefix = resolve_literal(arguments[1], text)
                template = None if prefix is None else prefix + "{parser message}"
            elif name.endswith("read_staff_json") and len(arguments) >= 3:
                # `read_staff_json(text, code, prefix)`: the code is given to
                # JSON of the wrong shape, with the parser's message after the prefix.
                prefix = resolve_literal(arguments[2], text)
                template = None if prefix is None else prefix + "{parser message}"
            elif name.endswith("json_unreadable") and len(arguments) >= 3:
                message = arguments[2]
                if re.fullmatch(r"(?:error|e|parse)\.to_string\(\)", message):
                    template = "{parser message}"
                elif PASSED_ON.match(message):
                    prefix, arm_variant = enclosing_arm(text, found.start())
                    if arm_variant:
                        template = core_sentence(alias_target(text, prefix, found.start()), arm_variant)
                        if template:
                            template = re.sub(r"\{[^}]*\}", "{parser message}", template)
                else:
                    literal = resolve_literal(message, text)
                    template = literal if literal is None else literal
                    if template is None and message.startswith("format!("):
                        template = resolve_literal(message, text)
            elif name.endswith("ApiError::new") and len(arguments) >= 3:
                # `ApiError::new(code, fields, message)`: the message is the template.
                template = next((found for found in resolve(text, found.start(), arguments[2]) if found), None)
            elif name in ("ApiError::new", "new"):
                continue
            else:
                continue
            sites[variant].append((f"{path.relative_to(ROOT).as_posix()}:{line}", template))
    return sites


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def build(codes: list[dict]) -> tuple[str, int]:
    sites = scan_sites(codes)
    by_area: dict[str, list[dict]] = {}
    for code in codes:
        by_area.setdefault(code["code"].split(".")[0], []).append(code)
    known = [area for area, _, _ in AREAS]
    unknown_areas = sorted(set(by_area) - set(known))
    undetermined = 0
    sections = []
    for area, title, covers in AREAS + [(area, area, "codes of an area this tool does not describe") for area in unknown_areas]:
        rows = by_area.get(area, [])
        if not rows:
            continue
        lines = [f"## {title} (`{area}`)", "", f"Covers {covers}: {len(rows)} code{'' if len(rows) == 1 else 's'}.", "",
                 "| Code | Fields | When the Kernel gives it | Message template(s) | Sites |",
                 "|---|---|---|---|---|"]
        for code in rows:
            found = sites.get(code["variant"], [])
            templates = []
            for _site, template in found:
                text = template if template is not None else "(not determined)"
                if text not in templates:
                    templates.append(text)
            if not found:
                templates = ["(no site in melo-api)"]
            if any(template in ("(not determined)", "(no site in melo-api)") for template in templates):
                undetermined += 1
            fields = ", ".join(f"`{name}`" for name in code["fields"]) or "none"
            message = "<br>".join(cell(template) for template in templates)
            lines.append(f"| `{code['code']}` | {fields} | {cell(code['description'])} | {message} | {len({site for site, _ in found})} |")
        sections.append((area, title, len(rows), "\n".join(lines)))
    summary = ["# MeloPresto Kernel error codes", "",
               "Generated by `tools/error_codes_table.py` from `ApiErrorCode::all()` (`cargo run -q -p melo-api --example error_codes`) and the message sites in the sources. A template's `{name}` is a value filled in at the site; `{parser message}` is the JSON parser's own message.", "",
               "Codes per area:", ""]
    for area, title, count, _ in sections:
        summary.append(f"- {title} (`{area}`): {count}")
    summary.append(f"- Total: {len(codes)}")
    summary.append(f"- Codes with a template not determined from the sources: {undetermined}")
    coarse = [code["code"] for code in codes
              if code["code"].split(".")[0] in ("chord", "song") and code["fields"] == ["detail"]
              and all(template == "{detail}" for _site, template in sites.get(code["variant"], []))]
    notes = ["## Notes", "",
             "- Coarse until the crate's own task: " + ", ".join(f"`{code}`" for code in coarse)
             + ". Each names the `melo-chord` or `melo-song` operation that refused, with that crate's sentence as the message and in the field `detail`; those two crates are not edited in this change.",
             "- `HostVoiceError` (through `HostVoiceErrorDto`) stays as it is and has no code: it is a plain-value enum with no sentence, returned on the audio path, where a refusal must not allocate (`RT-001`). The `host_voice_*` methods of `ModalEngine` return it."]
    return ("\n".join(summary) + "\n\n" + "\n".join(notes) + "\n\n"
            + "\n\n".join(section for *_, section in sections) + "\n"), undetermined


def template_pattern(template: str) -> re.Pattern:
    """A template as a pattern: each `{...}` and each `(...)` description matches any text."""
    if template.startswith("("):
        return re.compile(r".*", re.S)
    parts = re.split(r"\{[^{}]*\}", template)
    return re.compile("^" + ".*?".join(re.escape(part) for part in parts) + "$", re.S)


CORPUS_REFUSAL = re.compile(r"refused ([a-z0-9_]+\.[a-z0-9_]+\.[a-z0-9_]+) ")


def corpus_refusals(path: pathlib.Path):
    decoder = json.JSONDecoder()
    for line in path.read_text().splitlines():
        if line.startswith("reply: "):
            try:
                reply = json.loads(line[len("reply: "):])
            except json.JSONDecodeError:
                reply = None
            if isinstance(reply, dict) and reply.get("ok") is False and "code" in reply:
                yield reply["code"], reply["error"]
            continue
        start = 0
        while True:
            found = CORPUS_REFUSAL.search(line, start)
            if not found:
                break
            try:
                fields, end = decoder.raw_decode(line, found.end())
            except json.JSONDecodeError:
                start = found.end()
                continue
            if isinstance(fields, dict) and line.startswith(" | ", end):
                yield found.group(1), line[end + 3:]
            start = found.end()


def check_corpus(codes: list[dict], corpus: pathlib.Path) -> int:
    """Checks every coded refusal of an output-corpus run against its code's templates."""
    sites = scan_sites(codes)
    by_text = {code["code"]: code["variant"] for code in codes}
    seen: dict[str, int] = {}
    misses = []
    for code, message in corpus_refusals(corpus):
        seen[code] = seen.get(code, 0) + 1
        templates = [template for _site, template in sites.get(by_text.get(code, ""), []) if template]
        if code not in by_text:
            misses.append((code, message, "code not declared"))
        elif not any(template_pattern(template).match(message) or template_pattern(template).match(message.split(" ")[0]) for template in templates):
            # The corpus may print text after the message on the same line.
            if not any(template_pattern(template + "{rest}").match(message) for template in templates):
                misses.append((code, message, " / ".join(templates) or "(no template)"))
    print(f"coded refusals in the corpus: {sum(seen.values())} over {len(seen)} codes")
    print(f"refusals whose message matches no template of its code: {len(misses)}")
    for code, message, templates in misses:
        print(f"  {code}: {message[:200]!r}\n    templates: {templates[:300]}")
    return 1 if misses else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=pathlib.Path)
    parser.add_argument("--check-corpus", type=pathlib.Path,
                        help="check every coded refusal of a kernel-output-corpus run against its code's templates")
    args = parser.parse_args()
    codes = load_codes()
    if args.check_corpus:
        return check_corpus(codes, args.check_corpus)
    table, _undetermined = build(codes)
    if args.output:
        args.output.write_text(table)
    else:
        sys.stdout.write(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
