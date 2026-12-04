---
name: literature-graph
description: "Build and query a directional scientific literature knowledge graph with conservative entity alignment, evidence on nodes and edges, scoped relations, and JSON/GraphML exports."
---

# Literature Graph · 文献关系建图与证据查询

先读 /input/case.json、对应 task.md 和实际材料。围绕案例指定的科研问题列出实体类型、关系词表、比较条件和原文位置。节点区分模型、方法、数据集版本、指标、材料或研究对象。把“在不同设置下共享一个名字”的对象保留为独立节点。同名或缩写只在来源确证后登记为别名。

## 登记表与运行

`sources` 条目含 id、work、locator、text。`entities` 条目含 id、type、label、aliases（字符串数组）与 evidence。`relations` 条目含 id、subject、predicate、object、scope、status、polarity 与 evidence。evidence 项含 source 和 quote，指向最小原文证据。端点优先用稳定实体 ID。status 为 supported 的边才进入导出。polarity 为 affirmed、negated 或 uncertain，默认查询只返回已证实的肯定边。根据原文区分使用、比较、优于、作者提出、综述转述等关系；严格保留指标、条件和比较方向。

可在 `queries` 提供有 id 的查询，字段 `node`、`predicate`、`direction`（out、in 或 both）均可选。用 Python 3.9+ 运行 `python3 <skill-root>/scripts/graph.py ledger.json --out graph.json --graphml graph.graphml`。工具输出可核对的节点、方向及原始证据，拒绝歧义别名和未验证摘录。查询没有匹配边时记录原因，保留候选和冲突材料。不要把未匹配解释为原文明确否定。

在 /app/work 工作；交付与案例匹配的结构化节点、边、证据、查询结果及 /app/output/result.json，遵守原 output_contract 和 case_id。案例需要图形时按环境产生实际预览；机器可读文件保留为主产物。

## 最小调用示例

虚构片段 s1 为 `“系统 A 使用样本集 B。”`，定位 p.3 §数据。分别为系统 A 与样本集 B 登记有证据的实体 a、b，并登记 subject=a、predicate=uses、object=b、scope=该实验、status=supported、polarity=affirmed 的边，其证据为 s1 原句。查询 `{"id":"q1","node":"a","direction":"out","predicate":"uses"}` 示例返回该边和相应证据。若 A 的缩写同时指不同实体，脚本会列出候选，不按同名合并。
