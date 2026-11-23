# Saved pilot answers

Accepted delivery is not independent correctness grading.

## nvidia-minimax-flash

### coe001 — answered

During training, the gradient norm suddenly spikes and the loss jumps. Using the course material, explain what gradient clipping changes, what it preserves, and what follow-up checks should still be made.

Gradient clipping rescales the entire gradient vector before the optimizer update when its norm exceeds the threshold, limiting the update's magnitude; gradients whose norm is already at or below the threshold are left unchanged. [csci566::slides/F26-midterm-review-250p.pdf::p112::s111::c0] [csci566::slides/F26-midterm-review-250p.pdf::p159::s158::c0]

It preserves the gradient's direction: the optimizer still takes a step in the same direction, but with a smaller step length when clipping is triggered. [csci566::slides/F26-block3-neural-nets-278p.pdf::p241::s240::c0] [csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0]

Clipping is training triage, not a diagnosis: it limits the damage of the individual update, but finding the cause of the spike and loss jump remains a separate task. [csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0]

After the spike and loss jump, continue logging the gradient norm alongside the loss, and escalate as appropriate for the system by skipping the problematic batch, restoring a checkpoint, and checking the data and learning rate. [csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0]

### coe003 — answered

For the residual connection y = x + F(x), the review slide gives dL/dy = 3 and F'(x) = -0.25. Derive dL/dx, separating the identity-path and branch-path contributions, and explain why the result is smaller than 3.

By the chain rule, dL/dx = (dL/dy)(dy/dx) = 3[1 + F'(x)]. The identity path contributes 3 × 1 = 3, while the branch path contributes 3 × (-0.25) = -0.75. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

Therefore, dL/dx = 3 - 0.75 = 2.25. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

The result is smaller than 3 because the negative branch-path contribution cancels part of the identity-path contribution: the effective multiplier is 1 + F'(x) = 0.75, so 3 × 0.75 = 2.25 < 3. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

### coe006 — answered

One result claims TabPFN-3 beats tuned and ensembled baselines with one forward pass, while another says boosted trees remain strong and deep learning catches up with larger budgets and ensembling. Explain how both observations can be true and give the course policy for a fair comparison.

Both observations can be true because they describe different experimental conditions: TabPFN-3’s reported one-forward-pass win is compared with tuned and ensembled baselines, whereas TabArena finds that boosted trees remain strong contenders and that deep learning catches up when given larger budgets and ensembling. The results differ in time budget, ensembling, and data regime, so they are not necessarily contradictory. [csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0]

The course policy is to evaluate a tuned GBDT and TabPFN-3 under one common protocol. [csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0]

### coe012 — answered

A student points to a large attention weight and concludes that the corresponding token is the causal reason for a model's final prediction. Explain why the course says this conclusion is too strong and what attention weights do show.

The conclusion is too strong because a large attention weight is only a large coefficient in one layer’s particular mix of value vectors; the final prediction also depends on the value contents, other attention heads, and later layers. Inspecting weights can suggest a pattern, but it does not establish a causal explanation, so proposed explanations must be tested. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p65::s64::c0]

Attention weights show how a layer mixes its allowed value vectors: a larger weight means that the corresponding value vector receives a larger coefficient in that particular mix. They therefore describe contribution within the computation, not necessarily the token’s causal role in the final prediction. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p65::s64::c0] [csci566::slides/F26-block5-RNN-LSTM-Transformer-231p.pdf::p139::s138::c0]

## nvidia-bolt

### coe001 — error

During training, the gradient norm suddenly spikes and the loss jumps. Using the course material, explain what gradient clipping changes, what it preserves, and what follow-up checks should still be made.

Submission budget exhausted after rejection

### coe003 — answered

For the residual connection y = x + F(x), the review slide gives dL/dy = 3 and F'(x) = -0.25. Derive dL/dx, separating the identity-path and branch-path contributions, and explain why the result is smaller than 3.

For the residual connection $y = x + F(x)$, the gradient to $x$ is the sum of an identity path and a branch path, as shown in the review slide material. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

Given $dL/dy = 3$ and $F'(x) = -0.25$, the identity path contribution to $dL/dx$ is $3$ (since the identity path derivative is $1$, leading to $3 × 1 = 3$). [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

The branch path contribution to $dL/dx$ is $3 × (-0.25) = -0.75$. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

The total derivative $dL/dx$ is the sum of these contributions: $dL/dx = 3 + (-0.75) = 2.25$. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

The result $2.25$ is smaller than $3$ because the branch path cancels part of the identity path, as $1 + F'(x) = 1 + (-0.25) = 0.75$, which means $2.25 < 3$. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

### coe006 — answered

One result claims TabPFN-3 beats tuned and ensembled baselines with one forward pass, while another says boosted trees remain strong and deep learning catches up with larger budgets and ensembling. Explain how both observations can be true and give the course policy for a fair comparison.

Both observations can be true because the performance differences depend on the time budget, ensembling, and data regime; TabPFN-3 reports beating tuned and ensembled baselines with one forward pass, while TabArena shows boosted trees remain strong and deep learning catches up with larger budgets and ensembling. [csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0]

The course policy for a fair comparison is to evaluate a tuned GBDT and TabPFN-3 under one protocol. [csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0]

### coe012 — error

A student points to a large attention weight and concludes that the corresponding token is the causal reason for a model's final prediction. Explain why the course says this conclusion is too strong and what attention weights do show.

Submission budget exhausted after rejection

