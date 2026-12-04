---
name: evidence-notes
description: "Build searchable scholarly reading notes and study cards with section-aware structure, passage anchors, quantitative checks, and explicit limitations."
---

# Evidence Notes · 有证据定位的结构化文献笔记

先读 /input/case.json、对应 task.md 与实际文献。识别论文自己的章节顺序、研究问题、方法和数据、结果、局限、结论及补充材料。页码同时记录 PDF 实际页序和可用的印刷页码，表格优先定位到行、列和比较条件。单条笔记表达一个可检索的观点，附适用条件、数字及单位、证据角色和可核对的原文片段。

## 使用

将核实的源片段写入 evidence.json。各 `sources` 条目含 `id`、`work`（可用 DOI/标题）、`section`、`locator`、`text`。各 `notes` 条目含 `id`、`kind`、`statement`、`scope`、`status` 和 `evidence`。kind 可为 question、data、method、result、limitation、conclusion。status 可为 reported、inferred、missing、conflicting。evidence 里的每项含 `source` 与短 `quote`。必要时增加可逐字核对的 `reported_tokens`，如 `["12 ± 2", "ms"]`。

用 Python 3.9+ 标准库运行 `python3 <skill-root>/scripts/notes.py evidence.json notes.json`。它检查证据存在性、数字标记是否可回查，并支持用 `--search "词语"` 筛选。出现错配时回到原文校正，保留冲突来源。数字的组别、结果方向、因果性及限定条件需用上下文复核。对受限定结论用论文自己的条件表达，不从单个结果图推论总体结论。

交付可编辑笔记、结构化索引以及未确认项。尊重案例字段和作者叙述顺序。平台通常从 /skills/weekly-skill 加载，使用 /app/work 工作，最终在 /app/output 写结果文件及符合原 output_contract 的 result.json，保留原 case_id。

## 最小运行示例

虚构片段 s1 写着 `At 20 C, latency was 12 ms.`，位置 `p.2, Results`。笔记 n1 为 result，statement 为“20 C 条件下延迟 12 ms”，scope 写明该批次，status 为 reported；evidence 引 s1 的原句并登记数字标记 `["12", "ms"]`。执行上述命令后示例结果给出 `checked` 和原文位置。若登记 21 ms，结果会标明未核对标记。
