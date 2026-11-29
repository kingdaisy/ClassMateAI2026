# 课程问答的两套答案验证流程

工具型 agent 由 Groq 选择检索动作并生成候选答案。证据来自本题实际收集的课程索引片段、课程页，或启用相应工具时读取的网页与计算结果。每段正文带有可追溯的 ID。进入 verifier 的证据由提交的引用 ID 从本题注册表取回。题库中的正确选项、gold 页码和人工标签只在评分时使用。

```mermaid
flowchart TD
    Q[原题与公开选项] --> A[Groq agent 检索及阅读]
    A --> S[记录工具返回的证据 ID 与正文]
    S --> M[MiniCheck 模式：提交有序陈述及各自引用]
    S --> D[DeepEval 模式：提交完整答案及引用]
    M --> C[检查引用并用陈述渲染最终答案]
    D --> F[检查引用、选项与完整正文]
    C --> L[本地模型分别读取每条陈述及它引用的正文]
    L --> N[核对选项与可解析的独立等式]
    F --> T[Groq 从合并的已引用证据提取事实]
    T --> X[Groq 从答案和所选选项文本提取论断]
    X --> V[Groq 批量给每条论断判定]
    N --> G{这一模式的判定通过}
    V --> G
    G -->|是| R{Groq 最终复核原题完整性、矛盾与来源}
    G -->|否| E[将具体问题反馈给 agent]
    R -->|通过| O[返回带引用的回答]
    R -->|未通过| E
    E -->|修改或补证| A
    E -->|证据不足| B[明确拒答]
```

## MiniCheck

1. Groq 提交有序的 `{text, evidence_ids}`，选择题另交 `choice`。控制器用同一份陈述渲染要展示的答案，从而覆盖所有展示给学生的正文。
2. 每次让预训练英文模型 MiniCheck-Flan-T5-Large 看一条陈述，以及该陈述引用的原文。如果一条陈述引用多页，这几页可以合并。证据太长时用重叠窗口，保留完整的陈述，再取窗口中的最高支持分数。项目沿用作者的 FLAN 输入格式、首个解码位置上的两类 logits 和 softmax，在本地用 Transformers 推理。模型输出是支持分数，阈值事先定为 0.5。[模型卡](https://huggingface.co/lytang/MiniCheck-Flan-T5-Large) · [作者推理代码](https://github.com/Liyan06/MiniCheck/blob/main/minicheck/inference.py)
3. 选择题将公开选项文字与原题一起送去核验，证据取自首条陈述的引用。如果选择的是数值，而且回答给出独立 ASCII 等式，则核对选项与最后一个等式的结果。形如 `(11 + 2 - 3) // 2 + 1 = 6` 的独立等式还要用受限算术解释器重算。讲义能否支持公式仍由语义模型判定；应用到题目所给新数字时，语义模型有时会误拦。
4. 所有陈述和选项检查均通过才送最终 reviewer。任一项失败都将问题陈述反馈给 agent，可修改、补证或拒答。首次语义驳回后，总共可再执行一次检索或阅读。最后一次允许的提交仍被 MiniCheck 驳回，控制器以证据不足拒答。模型加载或推理错误记录为 `verification_error`，耗尽动作或时间预算另记。

## DeepEval

1. 对完整候选答案校验引用，去掉行内引用标记，选择题开头的字母替换为公开的选项全文。
2. DeepEval 4.3.4 的 `FaithfulnessMetric` 依次让 Groq 从**本答案引用的全部证据**抽取事实，从**整份答案**抽取论断，再批量判断每个论断是 `yes`、`no` 或 `borderline`。开启歧义惩罚，默认阈值为 1.0，要求有效的事实、论断和一致的判定条数。每次验证通常需要三次 Groq 调用。[DeepEval 官方方法](https://deepeval.com/docs/metrics-faithfulness)
3. 整体证据池适合跨页归纳，也可能让引用错页的论断通过。驳回后原有控制器可在预算内重新检索、修改、再验证或拒答。
4. 两种模式共用同一个最终 reviewer。它会对照原始问题、完整候选答案、引用证据和其他已收集证据，复查漏答、矛盾、数值假设与课程来源。最终答案需要通过 verifier 和 reviewer 两关。

## 运行

在已安装 backend 的 Python 环境中，加装可选依赖并取回固定版本的权重。以下命令从仓库根目录运行。

```bash
python -m pip install -r backend/requirements-minicheck.txt
python -c "from huggingface_hub import snapshot_download; snapshot_download('lytang/MiniCheck-Flan-T5-Large', revision='96eafd01cee2d16cf81aaa2fb226b14f422a37b3', local_dir='output/minicheck-flan', allow_patterns=['*.json','spiece.model','pytorch_model.bin'])"
```

加载顺序是环境变量 `MINICHECK_MODEL_DIR`、本仓库 `output/minicheck-flan`、Hugging Face 本地缓存。推理时只读本地文件。已下载的权重文件为 3,132,786,242 字节，SHA-256 为 `41291881e13c6235ed47149cec903bee9493e45d9d7325587a9fa2e266c526c0`。同一进程复用初始化的模型。

Linux、WSL 或容器内可运行完整工具型 agent，Groq 密钥沿用现有 `backend/.env`。

```bash
PYTHONPATH=.:backend python -m course_workflow.agent_cli \
  "Can gradient clipping fix vanishing gradients?" \
  --provider groq --course-only --answer-verifier minicheck \
  --db /path/to/course.db
```

将参数改为 `--answer-verifier deepeval` 可运行备份。现有命令省略该参数时沿用 DeepEval。FastAPI 网页使用独立的 baseline。评测及逐例记录见[同输入比较](../../results/minicheck-vs-deepeval/REPORT.zh.md)。

在 Windows 上可通过 WSL 运行上述命令。课程库可以从仓库附带的快照重建。[重建课程库](README.md#reproduce)
