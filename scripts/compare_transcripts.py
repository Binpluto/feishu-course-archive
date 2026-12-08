#!/usr/bin/env python3
"""Compare ordered transcript text without third-party dependencies.

Input must exclude navigation, comments and backlinks. Does not verify video,
image placement/loading, cloud persistence or authorization to delete anything.
Exit: 0 equal; 1 content differs; 2 invalid input/caption exclusions.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


def canonical(text):
    # Preserve punctuation, digits, speaker names and all substantive characters.
    return re.sub(r"[\s\u200b\ufeff]", "", text)


def compare(before, after, additions):
    baseline = canonical(before)
    current = canonical(after)
    if not baseline:
        raise ValueError("修改前正文为空，不能据此通过验收")
    seen = set()
    for addition in additions:
        if not isinstance(addition, str):
            raise ValueError("新增文字清单必须是字符串数组")
        token = canonical(addition)
        if not token or token in seen:
            raise ValueError("新增文字清单含空项或重复项")
        if token in baseline:
            raise ValueError("拟排除的文字存在于原文中，禁止忽略原有课程内容")
        if current.count(token) != 1:
            raise ValueError("每条新增文字必须在修改后正文中准确出现一次")
        seen.add(token)
        current = current.replace(token, "", 1)
    first = next((i for i, (a, b) in enumerate(zip(baseline, current))
                  if a != b), min(len(baseline), len(current)))
    equal = baseline == current
    return {
        "equal": equal,
        "before_characters": len(baseline),
        "after_characters": len(current),
        "excluded_additions": len(additions),
        "before_sha256": hashlib.sha256(baseline.encode()).hexdigest(),
        "after_sha256": hashlib.sha256(current.encode()).hexdigest(),
        "first_difference_index": None if equal else first,
        "scope": "仅比较已提取的正文；不证明图片、云端保存或视频完整性",
    }


def workspace_path(path):
    root = Path.cwd().resolve()
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("仅允许本次工作目录内的相对路径")
    resolved = (root / path).resolve()
    if root not in resolved.parents:
        raise ValueError("路径不能离开本次工作目录")
    return resolved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--captions-json", type=Path,
                        help="本轮新增且原文中不存在的图注等独立文字，JSON字符串数组")
    parser.add_argument("--output", type=Path,
                        help="写入新的核对报告；拒绝覆盖已有文件")
    args = parser.parse_args()
    try:
        args.before = workspace_path(args.before)
        args.after = workspace_path(args.after)
        if args.captions_json:
            args.captions_json = workspace_path(args.captions_json)
        if args.output:
            args.output = workspace_path(args.output)
        additions = (json.loads(args.captions_json.read_text(encoding="utf-8"))
                     if args.captions_json else [])
        if not isinstance(additions, list):
            raise ValueError("新增文字清单必须是JSON数组")
        report = compare(args.before.read_text(encoding="utf-8"),
                         args.after.read_text(encoding="utf-8"), additions)
        payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            # Exclusive creation also prevents accidentally overwriting input.
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(payload)
        print(payload, end="")
        return 0 if report["equal"] else 1
    except (OSError, ValueError, UnicodeError) as error:
        print(json.dumps({"equal": False, "error": str(error)},
                         ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
