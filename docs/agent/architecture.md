# Implemented ClassMateAI agent

```mermaid
flowchart TD
    Q[Original question and optional MCQ options] --> V[Validate public input]
    V -- valid --> D[Load indexed document IDs and titles]
    D --> B{Action, model, time and context budgets available?}
    B -- no --> ERR[Error: budget exhausted]
    B -- yes --> M[Model selects one action and arguments<br/>Short summary and question-parts checklist]
    S[(Per-question state<br/>Original question retained<br/>Evidence registry and observations<br/>Actions and resource use)] --> M
    M --> A{Validate structured action}
    A -- invalid --> O[Observation: specific validation feedback]
    A -- valid --> X{Selected action}
    X --> C[search_course: SQLite FTS5/BM25<br/>Reuse Zia's CorpusDBRetriever]
    X --> P[read_course: document, page, neighbors<br/>Reassemble indexed chunks by offsets]
    X --> W[search_web: real Tavily service<br/>Requires configured key]
    W --> DISC[Discovery results: titles, URLs, snippets<br/>NO evidence IDs; no snippet citations]
    DISC --> O
    X --> R[read_web: previously discovered URL<br/>Public HTTPS, redirect and transfer checks<br/>Fetch HTML/text body and provenance]
    X --> K[calculate: restricted AST arithmetic<br/>No eval, Python calls or shell]
    X --> U[submit_answer: ordered claim text and evidence IDs<br/>Structured MCQ choice]
    X --> ABS[Explicit abstention with reason]
    C --> T{Tool succeeded within deadline?}
    P --> T
    R --> T
    K --> T
    T -- no --> O
    T -- yes --> E[Validate actual tool evidence<br/>Bound source and registry sizes<br/>Mark truncation; preserve locations and URLs]
    E --> S
    E --> O
    O --> S
    O --> B
    U --> SUB{Submission budget remains?}
    SUB -- no --> ERR
    SUB -- yes --> DET{Validate collected evidence IDs<br/>Render all claims and inline citations<br/>Deduplicate references and render MCQ prefix}
    DET -- rejected --> O
    DET -- passed --> REV[Bounded semantic reviewer call<br/>Original request, candidate, cited evidence<br/>Other collected evidence for contradictions<br/>NO gold answers or offline rubrics]
    REV --> J{Original question covered?<br/>Claims supported and authority respected?<br/>No unresolved contradiction or uncertainty?<br/>No blocking issues? Suggestions are optional}
    J -- rejected --> O
    J -- approved --> OK[Answered with course, web, mixed<br/>or calculation provenance]
    M -- fatal model/configuration failure --> FAIL[Explicit error]
    REV -- invalid response schema --> O
    REV -- terminal API failure --> FAIL
    V -- invalid input --> FAIL
    D -- configuration or retrieval failure --> FAIL
    ERR --> LOG[Persist compatible JSONL trace<br/>Model calls including review<br/>Actions, observations, evidence, timing]
    FAIL --> LOG
    ABS --> LOG
    OK --> LOG
    LOG --> LC{Persistence succeeded?}
    LC -- yes --> OUT[Return terminal result]
    LC -- no --> LE[Return logging error]
    subgraph Offline evaluation boundary
      DS[Draft datasets and gold labels] --> PROJ[Allowlisted question/options projection]
      PROJ --> Q
      DS --> G[Offline metrics and blinded rating sheets]
      LOG --> G
      BASE[Selectable fixed retrieve-assess-answer/abstain baseline<br/>Same SQLite corpus, model, rendered question and settings] --> G
    end
```
