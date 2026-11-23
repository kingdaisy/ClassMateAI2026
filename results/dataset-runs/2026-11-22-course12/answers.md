# course12: complete returned answers

Both providers used identical question text, corpus and frozen revised agent. These are returned answers, not independent correctness ratings. Gold/reference answers and assessment rubrics are in the separate rating materials.

## coe001

During training, the gradient norm suddenly spikes and the loss jumps. Using the course material, explain what gradient clipping changes, what it preserves, and what follow-up checks should still be made.

### Gemini 3.5 Flash Lite — answered

Gradient clipping rescales the gradient when its norm exceeds a specified threshold so that a smaller step is taken instead of an overly large one. [csci566::slides/F26-block3-neural-nets-278p.pdf::p241::s240::c0] [csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0]

Gradient clipping preserves the overall direction of the gradient vector while modifying its magnitude or step length. [csci566::slides/F26-midterm-review-250p.pdf::p112::s111::c0] [csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0]

Follow-up checks and escalations include logging the gradient norm alongside the loss, skipping a bad batch, restoring a checkpoint, or checking the data and learning rate. [csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0]

Cited sources:

- `slides/F26-block3-neural-nets-278p.pdf` — PDF page 241; ID `csci566::slides/F26-block3-neural-nets-278p.pdf::p241::s240::c0`
- `slides/F26-block3-neural-nets-278p.pdf` — PDF page 243; ID `csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0`
- `slides/F26-midterm-review-250p.pdf` — PDF page 112; ID `csci566::slides/F26-midterm-review-250p.pdf::p112::s111::c0`

### NVIDIA Super — answered

Gradient clipping changes the gradient's magnitude/step length: when the gradient norm exceeds a threshold, the gradient is scaled down before the optimizer step (g' = min(1, c/||g||) · g), so the update takes a smaller step; gradients at or below the threshold are left unchanged, and clipping is not a fix for vanishing gradients. [csci566::slides/F26-block3-neural-nets-278p.pdf::p241::s240::c0] [csci566::slides/F26-midterm-review-250p.pdf::p159::s158::c0] [csci566::slides/F26-midterm-review-250p.pdf::p112::s111::c0]

Gradient clipping preserves the gradient direction: it takes a step in the same direction but with a smaller step, and global clipping applies one scale factor to the whole vector so the direction is kept. [csci566::slides/F26-block3-neural-nets-278p.pdf::p241::s240::c0] [csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0] [csci566::slides/F26-midterm-review-250p.pdf::p112::s111::c0]

Follow-up checks: log the gradient norm beside the loss (a norm spike often precedes a loss jump), treat clipping as triage rather than a cure, and depending on the system skip a batch, restore a checkpoint, or check the data and learning rate to find the cause, since clipping only limits the damage of one step. [csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0]

Cited sources:

- `slides/F26-block3-neural-nets-278p.pdf` — PDF page 241; ID `csci566::slides/F26-block3-neural-nets-278p.pdf::p241::s240::c0`
- `slides/F26-midterm-review-250p.pdf` — PDF page 159; ID `csci566::slides/F26-midterm-review-250p.pdf::p159::s158::c0`
- `slides/F26-midterm-review-250p.pdf` — PDF page 112; ID `csci566::slides/F26-midterm-review-250p.pdf::p112::s111::c0`
- `slides/F26-block3-neural-nets-278p.pdf` — PDF page 243; ID `csci566::slides/F26-block3-neural-nets-278p.pdf::p243::s242::c0`

## coe002

A pretrained matrix W is frozen and the layer Wx is replaced by (W + BA)x, where A and B are small trainable matrices. Explain which parameters receive updates, why backpropagation can still run through the frozen base, and which memory cost the course says may remain large.

### Gemini 3.5 Flash Lite — answered

Only the small matrices A and B receive updates, while none of the entries in the frozen base weight matrix W are updated. [csci566::slides/F26-block3-neural-nets-278p.pdf::p223::s222::c0]

Backpropagation can still run through the frozen base because gradients flow along paths from the loss through the adapters and intervening frozen layers to compute gradients for A and B. [csci566::slides/F26-block3-neural-nets-278p.pdf::p223::s222::c0]

While fewer trainable weights shrink the optimizer state memory, the course states that activation memory can still stay large. [csci566::slides/F26-block3-neural-nets-278p.pdf::p223::s222::c0]

Cited sources:

- `slides/F26-block3-neural-nets-278p.pdf` — PDF page 223; ID `csci566::slides/F26-block3-neural-nets-278p.pdf::p223::s222::c0`

### NVIDIA Super — answered

Only the small trainable matrices A and B receive updates; the pretrained matrix W is frozen and none of its entries is updated. [csci566::slides/F26-block3-neural-nets-278p.pdf::p223::s222::c0] [csci566::slides/F26-block7-training-transfer-352p.pdf::p250::s249::c0]

Backpropagation still runs through the frozen base because the backward pass follows paths from the loss to A and B through the intervening frozen layers; W still participates in the forward computation (Wx + BAx) and gradients flow through it, but W itself receives no update. [csci566::slides/F26-block3-neural-nets-278p.pdf::p223::s222::c0] [csci566::slides/F26-block7-training-transfer-352p.pdf::p253::s252::c0]

The memory cost that may remain large is activation memory: fewer trainable weights shrink the optimizer state, but activation memory can stay large, and the frozen W still must be stored. [csci566::slides/F26-block3-neural-nets-278p.pdf::p223::s222::c0] [csci566::slides/F26-block7-training-transfer-352p.pdf::p252::s251::c0]

Cited sources:

- `slides/F26-block3-neural-nets-278p.pdf` — PDF page 223; ID `csci566::slides/F26-block3-neural-nets-278p.pdf::p223::s222::c0`
- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 250; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p250::s249::c0`
- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 253; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p253::s252::c0`
- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 252; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p252::s251::c0`

## coe003

For the residual connection y = x + F(x), the review slide gives dL/dy = 3 and F'(x) = -0.25. Derive dL/dx, separating the identity-path and branch-path contributions, and explain why the result is smaller than 3.

### Gemini 3.5 Flash Lite — answered

For the residual connection y = x + F(x), the gradient with respect to x can be derived using the chain rule: dL/dx = (dL/dy) * (dy/dx). [csci566::slides/F26-block3-neural-nets-278p.pdf::p239::s238::c0]

Differentiating y with respect to x yields dy/dx = 1 + F'(x), separating the identity-path contribution (1) and the branch-path contribution (F'(x)). [csci566::slides/F26-block3-neural-nets-278p.pdf::p239::s238::c0]

Substituting the given values dL/dy = 3 and F'(x) = -0.25 into the expansion gives dL/dx = (dL/dy) * 1 + (dL/dy) * F'(x) = 3 * (1) + 3 * (-0.25) = 3 - 0.75 = 2.25. [csci566::slides/F26-block3-neural-nets-278p.pdf::p239::s238::c0]

The result 2.25 is smaller than 3 because the branch path has a negative derivative (F'(x) = -0.25), which contributes a negative term (-0.75) that subtracts from the identity path's contribution (3). [csci566::slides/F26-block3-neural-nets-278p.pdf::p239::s238::c0]

Cited sources:

- `slides/F26-block3-neural-nets-278p.pdf` — PDF page 239; ID `csci566::slides/F26-block3-neural-nets-278p.pdf::p239::s238::c0`

### NVIDIA Super — answered

For y = x + F(x), dy/dx = 1 + F'(x), so dL/dx = dL/dy · dy/dx = 3 · (1 + (-0.25)) = 3 · 0.75 = 2.25. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

Identity-path contribution: dL/dy · 1 = 3 · 1 = 3. Branch-path contribution: dL/dy · F'(x) = 3 · (-0.25) = -0.75. Sum: 3 + (-0.75) = 2.25. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

The result 2.25 is smaller than 3 because F'(x) = -0.25 is negative, so the branch path contributes -0.75 that partially cancels the identity path's +3; equivalently the total multiplier 1 + F'(x) = 0.75 is less than 1, shrinking the gradient rather than passing it through unchanged. [csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0]

Cited sources:

- `slides/F26-midterm-review-250p.pdf` — PDF page 109; ID `csci566::slides/F26-midterm-review-250p.pdf::p109::s108::c0`

## coe004

Explain how the CLIP contrastive-learning illustration trains an image-text representation. Describe what happens to correct and incorrect image-text pairs and what geometry this creates in the embedding space.

### Gemini 3.5 Flash Lite — answered

CLIP trains an image-text representation using contrastive learning, where the model processes a batch of image-text pairs and learns to associate the correct text with the corresponding image while distinguishing between correct and incorrect matches. [csci566::slides/F26-block4-CNN-317p.pdf::p241::s240::c0] [csci566::slides/F26-block10-SSL-LLM-OOD-341p.pdf::p119::s118::c0]

During this learning process, the model minimizes the distance between correct image-text pairs while increasing the distance between incorrect pairs. [csci566::slides/F26-block4-CNN-317p.pdf::p243::s242::c0] [csci566::slides/F26-block10-SSL-LLM-OOD-341p.pdf::p121::s120::c0]

This training approach creates a joint embedding space where images and their corresponding descriptive texts are located closer together. [csci566::slides/F26-block4-CNN-317p.pdf::p243::s242::c0] [csci566::slides/F26-block10-SSL-LLM-OOD-341p.pdf::p121::s120::c0]

Cited sources:

- `slides/F26-block4-CNN-317p.pdf` — PDF page 241; ID `csci566::slides/F26-block4-CNN-317p.pdf::p241::s240::c0`
- `slides/F26-block10-SSL-LLM-OOD-341p.pdf` — PDF page 119; ID `csci566::slides/F26-block10-SSL-LLM-OOD-341p.pdf::p119::s118::c0`
- `slides/F26-block4-CNN-317p.pdf` — PDF page 243; ID `csci566::slides/F26-block4-CNN-317p.pdf::p243::s242::c0`
- `slides/F26-block10-SSL-LLM-OOD-341p.pdf` — PDF page 121; ID `csci566::slides/F26-block10-SSL-LLM-OOD-341p.pdf::p121::s120::c0`

### NVIDIA Super — answered

CLIP trains a joint image-text representation using contrastive learning: a batch of (image, text) pairs is fed through an image encoder (ResNet- or ViT-based) and a text encoder (Transformer-based), and the two encoders are trained to associate each image with its matching caption. Course slides note training on 400M internet image-text pairs with batch size 32,768, 32 epochs, and cosine learning-rate decay. [csci566::slides/F26-block4-CNN-317p.pdf::p241::s240::c0] [csci566::slides/F26-block4-CNN-317p.pdf::p263::s262::c0]

For correct image-text pairs the objective pulls the image and text embeddings together (minimizing their distance), while for incorrect pairs it pushes the mismatched image and text embeddings apart (increasing their distance) within the same batch. [csci566::slides/F26-block4-CNN-317p.pdf::p241::s240::c0] [csci566::slides/F26-block4-CNN-317p.pdf::p243::s242::c0]

The resulting geometry is a shared joint embedding space in which images and the text that describe them lie close together, whereas non-matching image-text pairs are separated; correct pairs form nearby image-text clusters and incorrect matches are repelled. [csci566::slides/F26-block4-CNN-317p.pdf::p243::s242::c0]

Cited sources:

- `slides/F26-block4-CNN-317p.pdf` — PDF page 241; ID `csci566::slides/F26-block4-CNN-317p.pdf::p241::s240::c0`
- `slides/F26-block4-CNN-317p.pdf` — PDF page 263; ID `csci566::slides/F26-block4-CNN-317p.pdf::p263::s262::c0`
- `slides/F26-block4-CNN-317p.pdf` — PDF page 243; ID `csci566::slides/F26-block4-CNN-317p.pdf::p243::s242::c0`

## coe005

A tabular-data project compares XGBoost, LightGBM, and CatBoost. According to the course slide, explain one distinguishing engineering or modeling choice for each system and why treating an untuned run as a baseline is inadequate.

### Gemini 3.5 Flash Lite — answered

For XGBoost, a distinguishing modeling choice is its regularized objective with a second-order loss approximation. [csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0]

For LightGBM, a distinguishing engineering choice is histogram-binned features and best-first leaf-wise growth. [csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0]

For CatBoost, a distinguishing modeling choice is ordered target statistics for categories, plus ordered boosting. [csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0]

Treating an untuned run as a baseline is inadequate because an untuned baseline is not a true baseline. [csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0]

Cited sources:

- `slides/F26-block2-classical-ML-213p.pdf` — PDF page 110; ID `csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0`

### NVIDIA Super — answered

XGBoost: a regularized objective with a second-order loss approximation. [csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0]

LightGBM: histogram-binned features with best-first leaf-wise tree growth. [csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0]

CatBoost: ordered target statistics for categorical features, plus ordered boosting. [csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0]

An untuned run is not a valid baseline because these systems differ in engineering and defaults within one gradient-boosting family, so default settings do not reflect each method's tuned capability. [csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0]

Cited sources:

- `slides/F26-block2-classical-ML-213p.pdf` — PDF page 110; ID `csci566::slides/F26-block2-classical-ML-213p.pdf::p110::s109::c0`

## coe006

One result claims TabPFN-3 beats tuned and ensembled baselines with one forward pass, while another says boosted trees remain strong and deep learning catches up with larger budgets and ensembling. Explain how both observations can be true and give the course policy for a fair comparison.

### Gemini 3.5 Flash Lite — answered

Both observations can be true because the two results differ in their time budgets, ensembling strategies, and data regimes. [csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0]

The course policy for a fair comparison is to evaluate a tuned GBDT and TabPFN-3 under a single, unified protocol. [csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0]

Cited sources:

- `slides/F26-block2-classical-ML-213p.pdf` — PDF page 111; ID `csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0`

### NVIDIA Super — answered

Both observations can be true because they come from different experimental conditions: TabPFN-3's single-forward-pass win is reported against tuned and ensembled baselines in its own setting, while TabArena finds boosted trees remain strong and deep learning catches up only under larger budgets with ensembling; the course slide states they differ in time budget, ensembling, and data regime. [csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0]

Course policy for a fair comparison: evaluate a tuned GBDT and TabPFN-3 under one protocol. [csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0]

Cited sources:

- `slides/F26-block2-classical-ML-213p.pdf` — PDF page 111; ID `csci566::slides/F26-block2-classical-ML-213p.pdf::p111::s110::c0`

## coe007

Explain the distinct jobs of query, key, and value in the course attention material. Then distinguish learned projection matrices WQ, WK, WV from the input-dependent attention weights computed for one sentence.

### Gemini 3.5 Flash Lite — answered

In the course attention material, the query (Q) represents what a position is looking for and is compared with allowed keys, the key (K) indicates what a position offers for matching to determine its attention score, and the value (V) holds the information that contributes and is mixed using the attention weights. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p31::s30::c0]

Learned projection matrices WQ, WK, and WV are shared across token positions and are changed by training, whereas attention weights are scores calculated from Q and K for a specific input and position, being recomputed for each input so that a fixed trained model can attend differently in different sentences. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p32::s31::c0]

Cited sources:

- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 31; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p31::s30::c0`
- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 32; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p32::s31::c0`

### NVIDIA Super — answered

Query (Q): what this position is looking for; it is compared with the allowed keys. Key (K): what a position offers for matching; it determines the position's attention score. Value (V): what information the position contributes; values are mixed using the attention weights. The same input token can supply Q, K, and V through different projections. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p31::s30::c0]

WQ, WK, WV are learned projection matrices shared across token positions and changed by training. Attention weights are scores calculated from Q and K for this input and position, recomputed for each input; thus a fixed trained model can attend differently in different sentences. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p32::s31::c0]

Cited sources:

- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 31; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p31::s30::c0`
- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 32; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p32::s31::c0`

## coe008

Trace how course material says raw text becomes input to a Transformer. Explain the tokenizer's role, what a token ID means, what the embedding table does, and why subword tokenization helps with long or rare words.

### Gemini 3.5 Flash Lite — answered

Course material traces the path from text to model input by first passing raw text through a tokenizer, which splits text into vocabulary units and maps them to integer token IDs, after which an embedding table maps each ID to a learned vector that the Transformer consumes alongside position information. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p67::s66::c0]

The tokenizer's role is to bridge the gap between raw text and the numerical input required by the model by splitting text into vocabulary units and mapping those units to integer IDs. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p67::s66::c0]

A token ID is a vocabulary index whose numeric size carries no magnitude or inherent arithmetic meaning. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p67::s66::c0] [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p71::s70::c0]

The embedding table maps each token ID to a learned vector, allowing each token ID to select a corresponding row in the table. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p67::s66::c0] [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p71::s70::c0]

Subword tokenization helps with long or rare words by splitting them into smaller, semantically meaningful components or subwords. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p70::s69::c0]

Cited sources:

- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 67; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p67::s66::c0`
- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 71; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p71::s70::c0`
- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 70; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p70::s69::c0`

### NVIDIA Super — answered

Raw text becomes Transformer input by first being tokenized: because the model receives numbers while the input is text, a tokenizer splits the text into vocabulary units and maps them to integer IDs; an embedding table then maps each ID to a learned vector, and the Transformer consumes those vectors plus position information. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p67::s66::c0]

A token ID is a vocabulary index that selects a row of the embedding table; its numeric size carries no meaning, so token IDs are indices, not magnitudes, and each token ID produces one learned vector (three tokens produce three vectors). [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p67::s66::c0] [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p71::s70::c0]

The embedding table maps each token ID to a learned vector; each token ID selects a row of this table, turning discrete IDs into the dense vectors the Transformer processes. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p67::s66::c0] [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p71::s70::c0]

Subword tokenization helps with long or rare words by splitting them into smaller, semantically meaningful components or subwords (e.g., via Byte-Pair Encoding, WordPiece, or SentencePiece), improving vocabulary coverage through character/byte fallback rules instead of requiring every rare or long word to be a separate vocabulary entry. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p70::s69::c0]

Cited sources:

- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 67; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p67::s66::c0`
- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 71; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p71::s70::c0`
- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 70; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p70::s69::c0`

## coe009

During two consecutive training passes with dropout, what changes and what stays fixed? Explain why the course describes dropout as changing which features are available rather than changing the weights themselves.

### Gemini 3.5 Flash Lite — answered

During two consecutive training passes with dropout, the network's weights remain fixed while the random activation mask changes, resulting in a different subset of feature activations being kept and others being temporarily zeroed in each pass. [csci566::slides/F26-block7-training-transfer-352p.pdf::p140::s139::c0]

The course describes dropout as changing which features are available rather than changing the underlying weights because the model parameters (weights) are preserved while the dropout mask dynamically alters which hidden feature activations are accessible to subsequent layers at each training step. [csci566::slides/F26-block7-training-transfer-352p.pdf::p140::s139::c0]

Cited sources:

- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 140; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p140::s139::c0`

### NVIDIA Super — answered

Across two consecutive training passes, the network weights stay fixed while the activation mask changes: each pass randomly keeps a different subset of hidden activations and temporarily zeroes the rest, so a different set of features is available each time. [csci566::slides/F26-block7-training-transfer-352p.pdf::p140::s139::c0] [csci566::slides/F26-midterm-review-250p.pdf::p138::s137::c0]

The course frames dropout as changing which features are available rather than changing the weights because the weights themselves remain unchanged; only the random dropout mask determines which activations/features are passed through versus zeroed in a given training step. [csci566::slides/F26-block7-training-transfer-352p.pdf::p140::s139::c0] [csci566::slides/F26-midterm-review-250p.pdf::p138::s137::c0]

Cited sources:

- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 140; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p140::s139::c0`
- `slides/F26-midterm-review-250p.pdf` — PDF page 138; ID `csci566::slides/F26-midterm-review-250p.pdf::p138::s137::c0`

## coe010

Explain the distinction the course draws between the gradient-based update and weight decay in AdamW. Why should they not be treated as the same operation under adaptive updates?

### Gemini 3.5 Flash Lite — answered

The course distinguishes between the gradient-based update and weight decay in AdamW by pointing out that parameter shrinkage and the gradient-based update have different jobs, with AdamW decoupling weight decay from the adaptive gradient-based step. [csci566::slides/F26-block7-training-transfer-352p.pdf::p117::s116::c0] [csci566::slides/F26-block3-neural-nets-278p.pdf::p22::s21::c0]

They should not be treated as the same operation under adaptive updates because L2 penalties and weight decay differ when scaling factors are applied adaptively across different coordinates, making plain L2 regularization and decoupled weight decay unequal under Adam-style adaptive steps. [csci566::slides/F26-block7-training-transfer-352p.pdf::p117::s116::c0] [csci566::slides/F26-block2-classical-ML-213p.pdf::p100::s99::c0]

Cited sources:

- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 117; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p117::s116::c0`
- `slides/F26-block3-neural-nets-278p.pdf` — PDF page 22; ID `csci566::slides/F26-block3-neural-nets-278p.pdf::p22::s21::c0`
- `slides/F26-block2-classical-ML-213p.pdf` — PDF page 100; ID `csci566::slides/F26-block2-classical-ML-213p.pdf::p100::s99::c0`

### NVIDIA Super — answered

The course draws a functional distinction: the gradient-based update is the Adam-style adaptive step driven by the loss gradient (using momentum and squared-gradient magnitude estimates to rescale each coordinate), while weight decay is parameter shrinkage applied separately. In AdamW these are decoupled—loss gradient feeds the adaptive step, and weight decay is applied as a separate shrinkage rather than being folded into the gradient. [csci566::slides/F26-block7-training-transfer-352p.pdf::p117::s116::c0] [csci566::slides/F26-block3-neural-nets-278p.pdf::p22::s21::c0]

They should not be treated as the same under adaptive updates because an L2 penalty coupled to the gradient gets rescaled by the same per-coordinate adaptive factor (1/sqrt(v)), so its effective decay depends on each parameter's gradient magnitude and running second-moment estimate; decoupled weight decay shrinks weights directly and independently of that adaptive rescaling. The course notes L2/weight decay match under plain SGD but not under AdamW's decoupled form. [csci566::slides/F26-block7-training-transfer-352p.pdf::p112::s111::c0] [csci566::slides/F26-block2-classical-ML-213p.pdf::p100::s99::c0] [csci566::slides/F26-block7-training-transfer-352p.pdf::p117::s116::c0]

Cited sources:

- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 117; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p117::s116::c0`
- `slides/F26-block3-neural-nets-278p.pdf` — PDF page 22; ID `csci566::slides/F26-block3-neural-nets-278p.pdf::p22::s21::c0`
- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 112; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p112::s111::c0`
- `slides/F26-block2-classical-ML-213p.pdf` — PDF page 100; ID `csci566::slides/F26-block2-classical-ML-213p.pdf::p100::s99::c0`

## coe011

A model shows a gap between training and validation performance. Using the course regularization guidance, propose an evidence-based response rather than immediately applying every regularizer at once.

### Gemini 3.5 Flash Lite — answered

According to course guidance on addressing a gap between training and validation performance, one should diagnose the issue first and then choose interventions rather than applying every regularizer at once. [csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0]

The recommended approach involves comparing one controlled change at a time. [csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0]

Potential strategies include utilizing more or better data to improve coverage and inspecting labels or duplicates. [csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0]

Augmentation or weight decay can be applied by testing task-appropriate transformations and constraints. [csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0]

Dropout or early stopping should be used when they fit the model architecture and validation protocol. [csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0]

Cited sources:

- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 170; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0`

### NVIDIA Super — answered

A large gap between training and validation performance can suggest overfitting, so the first step is to diagnose the data pipeline—check the split, labels, and duplicates—before touching regularization. [csci566::slides/F26-block7-training-transfer-352p.pdf::p181::s180::c0] [csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0]

Follow the course's “diagnose, then choose” principle: make one controlled change at a time and compare, rather than immediately applying every regularizer at once. [csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0]

Read the learning curves as clues: if training keeps improving while validation falls, the pattern points to overfitting and suggests data or regularization, not simply more training budget or capacity. [csci566::slides/F26-block7-training-transfer-352p.pdf::p186::s185::c0] [csci566::slides/F26-midterm-review-250p.pdf::p18::s17::c0]

Select fixes matched to the diagnosis: more or better data with label/duplicate inspection; task-appropriate augmentation or weight decay; dropout or early stopping only when they fit the architecture and validation protocol. [csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0] [csci566::slides/F26-midterm-review-250p.pdf::p18::s17::c0]

Keep a single evaluation protocol, save the best validation checkpoint, and hold the test set out; avoid overfitting the validation set through many repeated selection runs. [csci566::slides/F26-block7-training-transfer-352p.pdf::p186::s185::c0] [csci566::slides/F26-block7-training-transfer-352p.pdf::p190::s189::c0]

Cited sources:

- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 181; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p181::s180::c0`
- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 170; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p170::s169::c0`
- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 186; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p186::s185::c0`
- `slides/F26-midterm-review-250p.pdf` — PDF page 18; ID `csci566::slides/F26-midterm-review-250p.pdf::p18::s17::c0`
- `slides/F26-block7-training-transfer-352p.pdf` — PDF page 190; ID `csci566::slides/F26-block7-training-transfer-352p.pdf::p190::s189::c0`

## coe012

A student points to a large attention weight and concludes that the corresponding token is the causal reason for a model's final prediction. Explain why the course says this conclusion is too strong and what attention weights do show.

### Gemini 3.5 Flash Lite — answered

The course states that concluding a token is the causal reason for a model's final prediction based on a large attention weight is too strong because the final prediction also depends on the contents of the value vectors, other attention heads, and subsequent layers. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p65::s64::c0]

Instead of establishing a causal explanation, inspecting attention weights only shows how a specific layer mixes its allowed value vectors, where a larger weight indicates a larger coefficient in that particular mix. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p65::s64::c0]

Cited sources:

- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 65; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p65::s64::c0`

### NVIDIA Super — answered

The conclusion is too strong because a large attention weight only indicates a larger coefficient in how that layer mixes its allowed value vectors; the final prediction also depends on the value contents, other heads, and later layers, so inspecting weights can suggest a pattern but does not establish a causal explanation. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p65::s64::c0]

Attention weights do show how this layer mixes its allowed value vectors (a larger weight means a larger coefficient in that particular mix), and they represent contribution, which the course treats as separate from a token's order/position and from which tokens are visible under the causal mask. [csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p65::s64::c0] [csci566::slides/F26-block5-RNN-LSTM-Transformer-231p.pdf::p139::s138::c0]

Cited sources:

- `slides/F26-block9-Attention-Decoding-MoE-231p.pdf` — PDF page 65; ID `csci566::slides/F26-block9-Attention-Decoding-MoE-231p.pdf::p65::s64::c0`
- `slides/F26-block5-RNN-LSTM-Transformer-231p.pdf` — PDF page 139; ID `csci566::slides/F26-block5-RNN-LSTM-Transformer-231p.pdf::p139::s138::c0`
