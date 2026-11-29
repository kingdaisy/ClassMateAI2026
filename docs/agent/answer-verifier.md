# Answer verifier：DeepEval 接入说明

MiniCheck 的逐句引用验证、与 DeepEval 共用的最终复核，以及运行入口见
[两套 verifier 的流程](minicheck.md)。[逐例对照](../../results/minicheck-vs-deepeval/REPORT.zh.md) 使用同一批课程证据和候选答案。

2026-11-26：工具型 agent 现支持 Groq，配置、输出适配和小批量实验见
[Groq 接入与复现实验](groq.md)。verifier 的方法与评分阈值保持不变。

本次变更将 DeepEval **4.3.4 的内置 `FaithfulnessMetric`** 接入工具型 agent 的
`submit_answer` 路径。使用原生 LLM 评分模式和内置模板，没有新训练模型，也没有
自定义 faithfulness 评分公式。新增代码负责适配已有 Gemini 客户端、调用预算、
结果记录和通过/驳回控制。

适用入口是 `course_workflow.agent_cli`、`eval/run_system.py --system agent` 和
`eval/compare_agent.py`。旧的 FastAPI 网页入口仍调用固定 baseline，本次没有把它
切换到 agent。不要将网页 baseline 的回答误认为已经经过此 verifier。

## 完整运行流程

```mermaid
flowchart TD
    Q[用户问题及可选选项] --> A[Agent 调用工具收集证据]
    A --> C[submit_answer 候选答案]
    C --> F{引用/格式/选项检查}
    F -->|失败| R[反馈给 agent]
    F -->|通过| T[DeepEval 从实际引用的证据提取 truths]
    T --> X[DeepEval 从完整候选答案提取 claims]
    X --> V[DeepEval 批量判断每条 claim]
    V --> S{有效结果且 score 达到阈值?}
    S -->|否| R
    S -->|是| J{已有 reviewer 检查完整性、矛盾及课程来源}
    J -->|通过| O[输出带引用的答案]
    J -->|不通过| R
    R --> A
    A -->|证据无法获得| AB[显式拒答]
    V -->|接口或解析失败| E[verification_error]
    A -->|预算耗尽| B[budget_exhausted]
    O --> L[保存 JSONL trace]
    AB --> L
    E --> L
    B --> L
```

### 1. 保留确定性检查

先检查引用 ID 是否来自本题的真实工具输出、引用是否重复、行内引用与结构化引用
是否一致、claim 是否出现在答案中，以及选择题选项是否与答案文字一致。
失败时不会消耗 DeepEval 调用。这里检查的是结构，不证明引用在语义上支持答案。

### 2. DeepEval 接收什么

| DeepEval 字段 | 本项目输入 |
|---|---|
| `input` | 原始问题；评测入口可能包含公开选项 |
| `actual_output` | 候选答案全部正文，移除已校验的引用标记；选择题将开头的选项字母替换为该选项的完整文字 |
| `retrieval_context` | 该答案实际引用的、已经收集到的证据正文 |

不传参考答案、正确选项标签、gold evidence、评分 rubric 或 `required_answer_units`。
DeepEval 自行从完整答案提取 claims，不将 agent 自报的 claims 列表当作唯一检查范围。

选择题的 `Answer: C` 是输出格式，课程证据未必含有字母 C。直接核验该字母会产生误拒绝。
因此适配层保留所有解释文字，并加入用户题目中所选选项的文字再交给内置 metric，
不读取标准答案，也不修改 DeepEval 的提示模板或评分规则。原始答案、选项及引用仍经过
确定性检查和原有 reviewer；核验实际输入另存为 `verified_output`，便于审计。
引用标记插在句末标点之前不会再导致 claim 文本匹配失败；这里只忽略引用和空白，
不忽略否定词或改写内容。

使用**实际引用证据的集合**，避免拿未引用的资料替答案背书。但集合级评分不保证
每个行内引用都对应正确的支持句，也不返回逐句精确的源文定位；现有 reviewer 和
独立人工引用评测仍有必要。网页搜索摘要不是证据，网页正文必须通过 `read_web` 获取。

### 3. 内置方法如何计算

当前固定版本在同步 LLM 模式中依次执行：

1. 从证据正文提取事实陈述 `truths`。
2. 从完整候选答案提取论断 `claims`。
3. 将 claims 与 truths 比较，批量返回 `yes / no / borderline` 及失败原因。

启用 `penalize_ambiguous_claims=True` 后，内置分数为：

```text
score = yes 的数量 / 所有有效 verdict 的数量
```

`no` 和 `borderline` 都不得分。它们是模型对一致性的判断，不是独立事实真值。
内置提示词侧重与证据是否一致；“没有明显矛盾”与“严格逻辑蕴含”并不完全等价。
因此本文把它称为 faithfulness 检查，不声称它是形式证明器或通用正确性判官。

默认阈值 `1.0` 要求所有判定通过，属于保守初始策略，**尚未由课程开发集校准**。
`strict_mode=False` 用于保留原始连续分数，便于未来分析；并不表示放宽默认阈值。
若放宽阈值，部分不通过的论断也可能被放行，应明确记录实验配置。

示例（说明用的假设判定，不是实测质量结果）：

| 候选答案中的论断 | 假设 verdict |
|---|---|
| Gradient clipping 可以缓解梯度爆炸 | yes |
| Gradient clipping 可以解决梯度消失 | borderline：给定证据不足 |

此时 score=0.5，在默认阈值下驳回。Agent 可以删改无依据的结论或补充支持证据，
再提交的新答案必须重新核验。不能因为后来得到高分，就覆盖前一次驳回记录。

若没有提取到任何 claim 或任何来源事实，即使库返回 1.0，也拒绝通过；claim/verdict 数量不一致、
无效 JSON、非有限分数等视为核验错误，不能当作支持证据。

### 4. 为什么保留已有 reviewer

Faithfulness 不单独判断回答是否答全，也不保证课件本身正确、复杂推导正确，或
外部知识能代表本课程规定。原有 reviewer 因此继续检查完整问题、其他已收集证据
中的矛盾，以及课程/外部来源边界。最终条件为：

```text
结构检查通过 AND DeepEval 通过 AND 已有 reviewer 通过
```

这次没有引入自定义 GEval 或新评分 rubric。两种语义检查均使用传入 agent 的同一
模型，但调用和上下文分开；它们可能存在相关错误，不能替代独立人工评测。

### 5. 调用次数、失败与拒答

`include_reason=False` 关闭第四次整体原因总结调用；各 claim 的失败原因仍记录在
verdict 中。正常非空答案需要 **3 次 DeepEval 模型调用**，全部串行，走已有
Gemini 客户端；没有默认 OpenAI judge，也没有另设隐形调用预算。

一个最短成功例子通常是：搜索动作 1 次 + 提交动作 1 次 + DeepEval 3 次 +
原 reviewer 1 次，共 6 次模型调用。多轮检索和重新提交会增加调用次数。

沿用默认上限：12 次动作、16 次模型调用、3 次提交、每题 180 秒、每次操作 30 秒。
所有 DeepEval 子调用都计入这些上限，成功/失败调用的 usage 和耗时进入原 trace。
CLI/评测 runner 的 Gemini 服务重试仍为 1 次尝试，DeepEval 不另起 provider 客户端。

| 情况 | 系统行为 |
|---|---|
| 分数不达标 | 保存驳回报告；反馈给 agent，可修改、补检索或拒答 |
| Agent 明确选择 abstain | `status=abstained`，保留原因 |
| 接口、依赖、解析或指标结构异常 | `status=error`, `error_category=verification_error` |
| 时间、模型调用或提交预算耗尽 | `status=error`, `error_category=budget_exhausted` |

预算耗尽不会伪装成拒答。Verifier 报错不会自动退回 legacy reviewer 后放行。

## 配置和运行

安装按 `backend/uv.lock` 固定的依赖：

```bash
uv sync --project backend --locked --group dev
```

当前 agent 的可取消硬超时依赖 POSIX signal，运行需要 Linux/macOS/WSL 主线程。
Windows 原生运行会明确报告配置错误；这是已有平台约束，本次没有用不可取消的
后台线程绕过超时。Windows 的工程测试对 alarm 使用测试替身，真实 deadline 测试跳过。

在仓库根目录，准备已有课程 SQLite 数据库，并在本地环境配置 Gemini key：

```bash
PYTHONPATH=.:backend backend/.venv/bin/python -m course_workflow.agent_cli \
  "Explain gradient clipping and its limitations." \
  --db /path/to/course.db --model-id gemini-3.5-flash-lite --course-only \
  --answer-verifier deepeval --faithfulness-threshold 1.0 \
  --log-path runs/verifier-demo.jsonl
```

模型使用实际有访问权限的 ID；上面沿用项目先前实验的配置，不代表本次已调用验证。

批量评测：

```bash
backend/.venv/bin/python eval/run_system.py \
  data/evaluation/csci566_pilot_v1/benchmark.json runs/agent-deepeval.jsonl \
  --system agent --condition agent-deepeval --db /path/to/course.db \
  --model gemini-3.5-flash-lite --course-only \
  --answer-verifier deepeval --faithfulness-threshold 1.0
```

`--answer-verifier legacy` 是明确标注的对照：保留旧 reviewer，但不调用 DeepEval。
默认值为 `deepeval`。`compare_agent.py` 也接受这两个参数，并写入 manifest、传给子进程。
每次实验使用新的输出路径，避免覆盖已有结果。

## Trace 中保存什么

`answer_verifications[]` 按提交顺序记录：指标方法和版本、模型 ID、阈值、分数、
通过/驳回/错误状态、实际证据 ID、提取的 claims、每条 verdict 和原因、调用数量、耗时。
每次提交的报告也进入 `tool_observations`，供下一步 agent 决策使用。

`model_calls[]` 使用 `faithfulness_truths`、`faithfulness_claims`、
`faithfulness_verdicts` 标记三个子调用，保留 usage、响应和耗时。总 token 用量应对
全部 `model_calls` 求和，不能只统计 `agent_action`。

新运行标记为 `tool-agent-v2-deepeval`。原先的固定 baseline 和已保存的实验数据不改写。
Action 的 wire schema 改为一个可选字段对象，选中工具后仍用严格的各工具 schema
验证；这是为解决分支 checkpoint 已记载的 Gemini 多对象 union 兼容问题。

## 如何评估这一改动

固定问题、模型、检索数据库和预算，对比 legacy reviewer 与 DeepEval + reviewer。
用独立人工标注评估错误放行、正确回答误拒、最终覆盖率、错误率、耗时和调用成本。
Verifier 得分不是测试集正确率，也不能用它给自己的改进作最终裁判。
开发集用于阈值选择，测试集不参与调阈值。

自动化测试使用真实 DeepEval 指标和脚本化的模型响应，验证接线、计数和失败行为；
它们不证明真实 LLM 的语义判断准确率。本次未进行在线模型质量实验。

## 本次本地验证结果

- Windows / Python 3.13，开启 `PYTHONUTF8=1`：后端和 corpus 测试 **140 passed, 1 skipped**。
- 跳过项为 POSIX 硬超时测试；Windows 的 agent 功能测试显式替换 alarm，不宣称验证了
  Windows 原生运行或真实网络超时。
- 新增/修改 Python 文件通过 Ruff；`uv lock --check` 和 `git diff --check` 通过。
- 全后端 lint 另有四个未修改的既有测试文件存在导入排序告警；至少已用 HEAD 原版
  `test_api.py` 复核该问题在此次变更之前存在。
- CLI 和评测 runner 的帮助输出确认公开了 verifier 模式和阈值参数。
- 首次全量测试因 Windows GBK 默认编码无法读取旧 UTF-8 fixture 失败；使用 UTF-8
  模式复跑通过，没有改写旧数据文件。

参考：[DeepEval Faithfulness](https://deepeval.com/docs/metrics-faithfulness)、
[DeepEval 模型适配接口](https://deepeval.com/guides/guides-using-custom-llms)。
