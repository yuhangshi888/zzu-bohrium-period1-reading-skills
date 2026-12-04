---
name: translation-ledger
description: "Translate scientific papers with paragraph alignment, stable terminology and verification of formulae, quantities, citations and labels. Use for long scientific translation and bilingual evidence review."
---

# Translation Ledger · 段落对齐与科学标记核验

在平台先读 /input/case.json 与对应 task.md，提取实际 PDF、原稿和目标语种。为标题、正文、图注、表格、脚注保存原顺序和稳定的段落 ID；每个段落附页码、章节或图表位置。先查清阅读顺序，再提取全称、缩写、多义术语和单位。优先沿用案例指定词表；同形异义按段落或章节给不同 ID 和译法。

## 调用与交付

1. 保存登记表 source.json 为 `{"paragraphs":[{"id":"p1","anchor":"p. 2, §Methods","source":"..."}],"glossary":[{"source":"holdout set","target":"留出集"}]}`。表格按单元格切分时把行、列、单位放在定位字段。对公式统一用 Markdown 数学分隔符，遇到复杂宏和 OCR 误识优先保留原样待查。
2. 用标准库 Python 3.9+ 执行 `python3 <skill-root>/scripts/align.py prepare source.json masked.json`。把各段的 masked 文本交给 Agent 翻译，保留所有 ⟦Q0001⟧ 样式占位符及指定术语。相邻段落、实体指代、公式定义和术语作为上下文传递。按句核对否定、限定范围、对照组和因果关系。
3. 将翻译写为 `{"paragraphs":[{"id":"p1","translation":"..."}]}`，执行 `python3 <skill-root>/scripts/align.py verify masked.json translated.json audited.json`。修正丢段、额外段、保护标记损坏及词表提示。数值标记可以随语序移动、校验不会判断其语义归属，需复核“哪个值属于哪个对象”。确需翻译单位格式或数词时记录依据，使用原文对照复核。
4. 输出可编辑译文、按源段落排序的双语对照、术语表和不确定项。按原 output_contract 保存 /app/output/result.json，使用原 case_id。受保护字段缺失的段落保留原文和待复核状态；没有复核完成的内容保持明确的边界。

在平台通常从 /skills/weekly-skill 加载。在 /app/work 保留中间文件和实际使用的对照清单。

## 最小调用示例

虚构输入段 p1 为 `The holdout set had 80 samples (Table 2).`，词表指定 `留出集`。prepare 将数字和表号变成两个占位符。译句示例 `留出集含 ⟦Q0001⟧ 个样本（见⟦Q0002⟧）。` 经 verify 恢复原数字、保留表号并报告词表命中。实际文档可按要求本地化表号前缀，同时保留编号并在证据日志记录。
