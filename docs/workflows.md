# How a release is reviewed

[Project overview](../README.md) · [Operator guide](runbook.md) · [Rule catalog](encounters.md)

## 1 · Scope and field policy

The six known fields must match the policy. Approval is a local configuration value. An aborted job may leave old reports on disk.

```mermaid
flowchart TD
    A[Read policy and request] --> B{Approved scope?}
    B -->|No| X[Abort run]
    B -->|Yes| C{Fields and actions valid?}
    C -->|No| X
    C -->|Yes| D{Weights total 100?}
    D -->|No| X
    D -->|Yes| E[Prepare masked copies]
    style E fill:#c8f2df,color:#143b33,stroke:#258473
    style X fill:#ffe2d5,color:#712710,stroke:#c45a39
```

## 2 · Comparing the delivered copy

The ranking query checks across keys. If another member's email and ID reappear together, the two matching fields contribute 35 and 45 points. The highest individual score is shown alongside the union of matched fields.

```mermaid
flowchart TD
    A[Decoded target] --> B{Complete key set?}
    B -->|No| X[Abort run]
    B -->|Yes| C[Compare with expected output]
    B -->|Yes| D[Find source hits by field]
    D --> E[Take maximum score per target]
    C --> F{Mismatch or match?}
    E --> F
    F -->|No| G[Clear row]
    F -->|Yes| H{Score at least 60?}
    H -->|Yes| I[High match]
    H -->|No| J{Any source hits?}
    J -->|Yes| K[Residual]
    J -->|No| L[Checkout difference]
    style G fill:#c8f2df,color:#143b33,stroke:#258473
    style I fill:#ffe2d5,color:#712710,stroke:#c45a39
```

The threshold is the shipped default. Even a score of zero blocks release if the retained plan value changes.

## 3 · Encounter checks

```mermaid
flowchart TD
    A[Visits] --> B[Count duplicate encounter keys]
    C[Patient registry] --> D[Left join on patient key]
    B --> D
    D --> E[Evaluate ten rules]
    E --> F[Count each failed check]
    E --> G[Count distinct failed rows]
    F --> H[31 findings]
    G --> I[30 flagged visits]
    I --> J[97 percent clean]
    style J fill:#e8e2ff,color:#332171,stroke:#7563bb
```

The diagram describes the injected encounter defects. Release scenarios use the separate clean encounter control.

## 4 · AI artifact review

```mermaid
flowchart TD
    A[Four synthetic messages] --> B{SQL signal?}
    B -->|No| C[No flag]
    B -->|Yes| D{Reviewer decision present?}
    D -->|No| E[Pending]
    D -->|Yes| F{Decision and reason valid?}
    F -->|No| X[Reject invalid input]
    F -->|Yes| G[Confirmed or false positive]
    E --> H[Review queue]
    G --> H
    style E fill:#e8e2ff,color:#332171,stroke:#7563bb
```

The report keeps artifact IDs and signals, never the message bodies. The fixture exercises a review workflow, not a trained classifier.

## 5 · Why a refresh needs another check

```mermaid
sequenceDiagram
    participant Feed as Synthetic feed
    participant Check as Validation job
    participant Review as Reviewer
    Feed->>Check: Initial masked copies
    Check-->>Review: HOLD · four asset exceptions plus return issues
    Feed->>Check: Regenerated copies
    Check-->>Review: PASS · replay
    Feed->>Check: Refresh with cross-row copy
    Check-->>Review: HOLD · CSV score 80
    Feed->>Check: Regenerated copies
    Check-->>Review: PASS · recovery
```

These runs recreate fixtures independently. They do not repair real data or send notifications.
