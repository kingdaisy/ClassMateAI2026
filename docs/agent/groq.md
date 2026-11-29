# Groq 接入与复现实验

Groq 已接入工具型 agent 的命令行和评测入口。生成答案、原有 reviewer、DeepEval
都使用同一个 Groq 模型；DeepEval 仍是本地安装的内置 `FaithfulnessMetric`，无需
DeepEval 云端 API key。完整验证方法见 [answer-verifier.md](answer-verifier.md)。
网页/FastAPI 当前仍使用原有 baseline；这次没有切换网页入口。

## 配置与入口

在本地 `backend/.env` 填写以下字段。该文件被 Git 忽略，不要复制进实验报告。

```dotenv
GROQ_API_KEY=填写你自己的密钥
GROQ_MODEL=openai/gpt-oss-120b
```

显式传入 `--provider groq` 才使用 Groq。默认 provider 仍为 Gemini。
agent 的硬超时依赖 POSIX 主线程，Windows 用户请通过 Linux 容器或 WSL 运行。
以下是 Linux 环境中从仓库根目录执行的单题命令：

```bash
PYTHONPATH=.:backend backend/.venv/bin/python -m course_workflow.agent_cli \
  "What is the difference between supervised and unsupervised learning?" \
  --provider groq --course-only \
  --db /path/to/course.db \
  --answer-verifier deepeval --faithfulness-threshold 1.0 \
  --log-path runs/groq-demo.jsonl
```

`eval/run_system.py --system agent` 也支持 `--provider groq`；使用该通用入口时，
请显式加 `--total-seconds 600`。成对比较使用 `eval/run_verifier_comparison.py`，
Groq 默认每题 600 秒，两组均为 16 次模型调用、12 次行动、最多 3 次答案提交。
`eval/compare_agent.py` 仍是原有 Gemini 评测入口，不提供 Groq 切换。

## 一次问答如何运行

1. Groq 选择下一步行动：检索课程、读取页面、计算、提交候选答案或拒答。
2. 本地 controller 校验行动参数，执行工具，把真实返回内容登记为 evidence。
3. Groq 根据问题和 evidence 生成候选答案，并填写引用和 claim 映射。
4. 本地先检查引用 ID、行内标记、claim 映射和选择题选项的一致性。
5. DeepEval 分别提取证据事实、提取候选答案 claims、判断每条 claim 是否被证据支持。
   这三个模型调用都通过 Groq，计入同一个问题的调用和时间预算。
6. Faithfulness 达到 1.0 后，再交给原有 reviewer 检查问题覆盖、矛盾、课程权威等。
   被驳回的答案反馈给 agent；它可以补检索、修改答案或拒答，直到通过或预算耗尽。

这里的证据来自本地课程数据库的实际工具返回，verifier 只检查候选答案引用的证据。
答案是 agent 刚生成的候选答案。题库的正确答案只给离线评分器，不进入这条 pipeline。
`legacy` 对照保留原有 reviewer，只跳过 DeepEval，因此不是完全没有审核的模型。

## Groq 的输出适配

行动选择使用与实际工具同名的原生函数，例如 `search_course`、`read_course`、
`submit_answer` 和 `abstain`。根据 controller 的能力开关公开网页/计算工具。
每次只允许一个函数调用；适配层把函数名和参数转换为原有 Action JSON，controller
继续使用原有 Pydantic schema 验证并执行。Groq 不直接执行数据库或本地工具。
未知函数、多个函数调用或未完成输出不能作为合法行动。

早期版本只注册 `emit_action` 包装函数，实测发现模型直接调用 `read_course`，
被 Groq 以“工具未注册”拒绝。v5 改用真实工具名，并在同一个失败上下文上确认新传输
能得到合法行动。这解决的是传输契约，不修改检索证据或 verifier 评分标准。

reviewer、事实提取和论断提取使用 Groq 的 best-effort JSON Schema，再由 Pydantic 校验。
对 GPT-OSS 120B 和 20B 的逐条判定请求，适配层使用 JSON Object 模式。DeepEval 的
Pydantic schema 会校验枚举字段与理由类型，控制器还会核对判定条数。
较早的严格传输格式要求显式填写 `reason`，导致部分省略理由的正向判定返回 HTTP 400。
同一批候选的复测见[双 verifier 对比](../../results/minicheck-vs-deepeval/REPORT.zh.md)。

Groq 明确返回 `tool_use_failed` 或 `json_validate_failed` 时，记录为模型输出错误。
行动阶段交给现有修正循环，消耗行动和调用预算；verifier 无法完成时记录验证错误，不放行。
每个请求只有一次传输尝试，没有隐藏重试或模型切换。认证、配额及其他请求错误会停止
该次问答；成对实验还会触发相应的停止条件。

## 限流与记录

采用单 worker，模型温度 0、`reasoning_effort=low`、最多 2,048 completion tokens。
本地按序列化请求字节估算输入 tokens，并预留最大输出；61 秒窗口内预算 7,500 tokens。
收到实际 usage 后更新预留值。超过窗口的粗略估算会独占一个空窗口后发送，由 Groq
判断真实 token 限制；估算本身不再作为拒绝请求的硬门槛。估算不是精确 tokenizer，不能
保证其他客户端同时使用同一账户时仍不触及限流。HTTP 429 会停止实验，不截断证据。

等待限流配额不占 30 秒的单次 API 超时，但占每题 600 秒总预算。日志保存等待时间、
模型任务类型、成功/失败、HTTP 状态和已报告的 tokens。失败请求没有 usage 时不臆测其消耗，
因此统计的 reported tokens 不等于完整账单。模型内部 reasoning 字段和 API key 不写入日志。

## 成对端到端比较

`eval/run_verifier_comparison.py` 在同一课程题库、模型、数据库和资源预算下运行
`legacy` 与 `deepeval`。在新的输出目录中准备 `selected-bank.json` 和 `corpus.db`，
然后将以下命令中的 `/path/to/prepared-comparison` 换成该目录。

```bash
out=/path/to/prepared-comparison
PYTHONPATH=.:backend backend/.venv/bin/python eval/run_verifier_comparison.py \
  --out "$out" --provider groq --run --limit 3
```

官方接口说明：[工具调用](https://console.groq.com/docs/tool-use/overview)、
[结构化输出](https://console.groq.com/docs/structured-outputs)、
[速率限制](https://console.groq.com/docs/rate-limits)。实际额度以账户控制台为准。
