#!/usr/bin/env python3
"""修正 report.md 章节结构与头部数据。

做四件事：
1. 把「## 六、同模型同任务」整块从文件末尾移到「## 七、局限」之前
2. 原「六、局限」→「七、局限」；「七、对生态运营岗」→「八、…」；「八、复现」→「九、复现」
3. 头部「样本：4 个 run｜工具：3 款」→「样本：6 个 run｜工具：4 款」
4. 头部实验日期改为 2026-12-09～12-10

原文件先备份为 report.md.bak
"""
import pathlib
import sys

p = pathlib.Path("report.md")
if not p.exists():
    sys.exit("找不到 report.md，请在仓库根目录执行")
s = p.read_text(encoding="utf-8")

MARK_NEW = "## 六、同模型同任务"
if MARK_NEW not in s:
    sys.exit("找不到新增的第六节，可能已修过或追加失败")

i = s.index(MARK_NEW)
block = s[i:].rstrip("\n") + "\n"
rest = s[:i]

# 1) 原章节重新编号
for old, new in [
    ("## 六、局限", "## 七、局限"),
    ("## 七、对生态运营岗的三条可迁移结论", "## 八、对生态运营岗的三条可迁移结论"),
    ("## 八、复现", "## 九、复现"),
]:
    if old not in rest:
        sys.exit(f"找不到要改的标题：{old}")
    rest = rest.replace(old, new)

# 2) 插到「七、局限」之前
j = rest.index("## 七、局限")
out = rest[:j].rstrip("\n") + "\n\n" + block + "\n" + rest[j:]

# 3) 头部数据
before = out
out = out.replace("样本：4 个 run｜工具：3 款", "样本：6 个 run｜工具：4 款")
out = out.replace("实验日期：2026-12-09｜", "实验日期：2026-12-09～12-10｜")
if "样本：6 个 run｜工具：4 款" not in out:
    print("⚠️  头部「样本」没替换成功，需手工检查第 3 行")

p.with_suffix(".md.bak").write_text(s, encoding="utf-8")
p.write_text(out, encoding="utf-8")

print("=== 修正后的章节标题 ===")
for n, line in enumerate(out.splitlines(), 1):
    if line.startswith("## "):
        print(f"{n:>4}: {line}")
print("\n=== 头部 3 行 ===")
print("\n".join(out.splitlines()[1:4]))
print("\n原文件已备份为 report.md.bak")
