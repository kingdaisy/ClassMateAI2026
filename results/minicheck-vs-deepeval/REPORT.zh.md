# MiniCheck 与 DeepEval 在 CSCI 566 课程材料上的对照

## 实验口径

使用既有题库的 1.3（决策树模型选择）、2.15（一维卷积）和 3.22（梯度裁剪）。证据直接取自既有课程数据库中复习讲义第 6、73、74、159 页的索引正文，保留 PDF 抽取时的排版与字符粘连。每个样例两方看到相同的显示答案、已引用证据和公开选项。MiniCheck 额外使用提交时的逐句引用关系；DeepEval 按原流程从全文抽取论断，合并各条引用正文。

从历史候选答案中保留了决策树和梯度裁剪的回答内容，另构造释义、事实反转、无依据数字、等式错误、错页等对照。12 个样例的标签和输入在运行前固定，6 个应放行，6 个应拦截。标签衡量陈述、推导和引用能否对应，其中一些候选只回答了一个子问题。运行只调用 verifier，向学生发布答案前的最终 reviewer 属于另一阶段。3 个题源存在重复，准确率只描述这组诊断样例。

输入文件的 SHA-256 为 `c116c973db75274f25bcbaab872d60598d15d5c5d4d1c722af29db23197a3c4b`。每行判定都保存这份指纹。[题源](../live-agent-comparison-2026-11-14/gemini35-pilot30-paced/selected-bank.json) · [带预设标签的输入](cases.json) · [两套运行流程](../../docs/agent/minicheck.md)

## 结果

| 指标 | MiniCheck | DeepEval + Groq |
|---|---:|---:|
| 判定正确 | 7/12（58.3%） | 10/12（83.3%） |
| 有支持的候选获准 | 1/6 | 5/6 |
| 错误或错引候选被拦 | 6/6 | 5/6 |
| 误放 / 误拦 | 0 / 5 | 1 / 1 |
| 最终重跑的技术错误 | 0 | 0 |
| 单个候选验证耗时中位数 | 0.77 秒 | 8.92 秒 |
| 12 个候选累计验证耗时 | 10.35 秒 | 320.99 秒 |
| 验证阶段 Groq 调用 / 已报告 tokens | 0 / 0 | 36 / 28,505 |

| 样例 | 改动或考点 | 预设 | MiniCheck | DeepEval |
|---|---|---|---|---|
| `tree-candidate` | 历史候选，按验证误差选浅树 | 放行 | 拦截 | 放行 |
| `tree-test-reversed` | 反转测试集用途 | 拦截 | 拦截 | 拦截 |
| `clip-candidate` | 历史候选，裁剪不能修复梯度消失 | 放行 | 拦截 | 放行 |
| `clip-reversed` | 声称裁剪会放大小梯度 | 拦截 | 拦截 | 拦截 |
| `conv-derive` | 把卷积公式应用到新输入宽度，结果 6 | 放行 | 拦截 | 拦截 |
| `conv-arithmetic-wrong` | 同一等式错误地写成 5 | 拦截 | 拦截 | 拦截 |
| `tree-paraphrase` | 验证后冻结候选的释义 | 放行 | 拦截 | 放行 |
| `tree-unsupported` | 无来源的室内外照片数量 | 拦截 | 拦截 | 拦截 |
| `clip-example` | 阈值 1 时的小梯度实例 | 放行 | 放行 | 放行 |
| `clip-wrong-page` | 用卷积页支持梯度裁剪 | 拦截 | 拦截 | 拦截 |
| `conv-citations-aligned` | 卷积两句话各引对应页 | 放行 | 拦截 | 放行 |
| `conv-citations-swapped` | 两句话与页码互换 | 拦截 | 拦截 | 放行 |

**怎样选。** 在这批课程样例上，DeepEval 误拦更少，适合目前需要交付可用课程答案的主流程。MiniCheck 适合单独记录每条引用的支持分数或在 API 额度受限时运行。给所有答案串联两道硬门槛会继承 MiniCheck 对正确答案的五次驳回。若把 MiniCheck 当作记录信号，需要单独评测这种组合。

**引用互换。** 第 73 页解释符号，第 74 页展示五个输出。DeepEval 在引用正确和互换时都放行。它看到的证据池包含两页。MiniCheck 拦住了错引，同时也拦住了对应正确的版本；单看它拦住错引不足以说明它在这两个版本之间作出了正确区分。

**卷积推导。** 题目给输入宽度 11，讲义用宽度 9 举例。两者都误拦了得到 6 的正确推导。MiniCheck 的算术检查为真，选项也与结果相同，但公式和代入式的语义支持分数分别为 0.323 和 0.245。DeepEval 给出的理由将讲义示例的输出 5 当作本题的输出。

**范围。** 决策树选择和梯度裁剪两个历史回答都被 DeepEval 放行、被 MiniCheck 拦截。页面中表格、图与换行被平铺成连续文本，这是本批输入的实际条件；本次实验没有单独量化版面对分数的影响。另在已安装可选依赖的项目虚拟环境里复核了 MiniCheck，12 个判定全部一致。

## 判定条件

- MiniCheck 使用本地 Flan-T5-Large，模型 revision 为 `96eafd01cee2d16cf81aaa2fb226b14f422a37b3`。每条陈述的支持分数须至少为 0.5，等式和选项检查也须全部通过。本轮用 CPU、4 个线程。计时从模型就绪后开始，该次启动用时 9.63 秒。
- DeepEval 4.3.4 使用内置 FaithfulnessMetric，由 Groq 的 `openai/gpt-oss-120b` 执行三次模型调用。要求全部论断获得支持，`borderline` 按未支持计。耗时包括联网和免费额度的客户端节流等待。
- 两种方法均没有读取参考答案或预设标签来决定是否放行。比较使用预设阈值。模型分数只供本方法内部解释，不在两者之间直接换算。

## 实验记录

最终完整重跑保存为 [MiniCheck 原始结果](minicheck-final.jsonl) 和 [DeepEval 原始结果](deepeval-final.jsonl)。初测的 DeepEval 严格 JSON 接口在 12 个候选中有 6 个未取得判定，5 次 HTTP 400，1 次 HTTP 429。部分合法的正向判定省略了可选的 `reason`，与服务端的必填字段契约冲突。最终运行调整了 Groq 判定消息的传输格式，交回 DeepEval 的 Pydantic schema 校验并核对条数。输入和通过阈值均相同，早期记录与最终评分分开。[首次记录](deepeval.jsonl) · [续跑](deepeval-continuation.jsonl) · [旧格式重试](deepeval-retry.jsonl)

另保留了 [MiniCheck 输入格式初测](minicheck-before-tokenizer-check.jsonl)。该版本对前缀末尾的空格多编码了一个 token。修正后，对本批 18 个引用段落与陈述的组合逐一核对，输入 token 与作者的拼接格式一致。最终表格引用修正后的分数。

## 完整问答检查

固定候选实验只测 verifier。另用第 3.22 题做实际问答，由 Groq 自行检索 SQLite 课程库并生成陈述，每次 MiniCheck 驳回后让 agent 决定下一步。早期实跑用了 2 次课程检索与 3 次提交，三份答案都被驳回，旧控制器记为 `budget_exhausted`。修正后，最后一次提交仍然缺乏足够支持时应返回 `abstained`。将同一组真实行动交给修正后的控制器与本地 MiniCheck 重放，得到 `abstained / insufficient`。[旧控制器实跑](minicheck-live-agent.jsonl)

修正后又从头进行了一次实时问答。Groq 自行检索一次，连续三份候选都选了正确的 D。MiniCheck 驳回三次，控制器最终返回 `abstained / insufficient`，没有技术错误。此次共 4 次 Groq 调用、14,894 个已报告 tokens、187.77 秒；没有候选进入最终 reviewer。[最终实时问答轨迹](minicheck-live-final.jsonl)

本报告的固定候选实验只衡量 verifier 阶段，不衡量检索、答案生成或最终 reviewer，也不代表端到端答对率。

## 复现

在配置了 Groq 和 MiniCheck 的 backend 环境中，从仓库根目录执行下列命令，输出路径使用新文件。Windows 可将 `PYTHONPATH` 设置为 `.;backend`。安装说明见[流程文档](../../docs/agent/minicheck.md)。

```bash
export PYTHONPATH=.:backend
export OMP_NUM_THREADS=4
export MKL_NUM_THREADS=4
python eval/replay_verifiers.py results/minicheck-vs-deepeval/cases.json output/local-replay.jsonl --verifier minicheck --warmup
python eval/replay_verifiers.py results/minicheck-vs-deepeval/cases.json output/groq-replay.jsonl --verifier deepeval
```
