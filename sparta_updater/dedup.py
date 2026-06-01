"SPARTA updater helper"

import re


def extract_rule_blocks(prolog_text: str) -> list[tuple[str, str | None]]:
    "SPARTA updater instruction.\n"
    lines = prolog_text.split("\n")
    blocks: list[tuple[str, str | None]] = []
    current_lines: list[str] = []
    in_rule = False

    for line in lines:
        stripped = line.strip()

        if not in_rule and stripped.startswith("interaction_rule("):
            if stripped.endswith(")."):
                if current_lines:
                    blocks.append(("\n".join(current_lines), None))
                    current_lines = []
                sig = rule_signature(stripped)
                blocks.append((line, sig))
            else:
                in_rule = True
                current_lines.append(line)
        elif in_rule:
            current_lines.append(line)
            if stripped.endswith(")."):
                rule_text = "\n".join(current_lines)
                sig = rule_signature(rule_text)
                blocks.append((rule_text, sig))
                current_lines = []
                in_rule = False
        else:
            if current_lines:
                blocks.append(("\n".join(current_lines), None))
                current_lines = []
            blocks.append((line, None))

    if current_lines:
        blocks.append(("\n".join(current_lines), None))

    return blocks


def dedup_interaction_rules(prolog_text: str) -> str:
    "SPARTA updater instruction.\n"
    blocks = extract_rule_blocks(prolog_text)

    seen_sigs: set[str] = set()
    result_lines: list[str] = []
    for text, sig in blocks:
        if sig is not None:
            if sig in seen_sigs:
                continue
            seen_sigs.add(sig)
        result_lines.append(text)

    return "\n".join(result_lines)


def rule_signature(rule_text: str) -> str:
    "SPARTA updater instruction.\n"
    text = re.sub(r"%[^\n]*", "", rule_text)

    rd_idx = text.find("rule_desc(")
    if rd_idx >= 0:
        depth = 0
        for i in range(rd_idx, len(text)):
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
                if depth == 0:
                    text = text[:rd_idx] + text[i + 1:]
                    break

    # interaction_rule( ( head(args) :- body ), rule_desc(...) ).
    ir_idx = text.find("interaction_rule(")
    if ir_idx < 0:
        return re.sub(r"\s+", " ", text).strip()

    search_start = ir_idx + len("interaction_rule(")
    inner_paren = text.find("(", search_start)
    if inner_paren < 0:
        return re.sub(r"\s+", " ", text).strip()

    depth = 1
    inner_end = len(text)
    for i in range(inner_paren + 1, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                inner_end = i
                break

    inner = text[inner_paren + 1:inner_end].strip()

    sep = inner.find(":-")
    if sep < 0:
        return re.sub(r"\s+", " ", inner).strip()

    head_raw = inner[:sep].strip()
    body_raw = inner[sep + 2:].strip()

    head = re.sub(r"\s+", "", head_raw)

    body_preds: list[str] = []
    depth = 0
    current: list[str] = []
    for ch in body_raw:
        if ch == "(":
            depth += 1
            current.append(ch)
        elif ch == ")":
            depth -= 1
            current.append(ch)
        elif ch == "," and depth == 0:
            pred = "".join(current).strip()
            if pred:
                body_preds.append(re.sub(r"\s+", "", pred))
            current = []
        else:
            current.append(ch)
    last = "".join(current).strip()
    if last:
        body_preds.append(re.sub(r"\s+", "", last))

    return head + ":-" + ",".join(sorted(body_preds))
