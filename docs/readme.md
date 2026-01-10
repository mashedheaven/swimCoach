flowchart LR
    U[User] --> M[Image / Video]
    M --> P[Preprocessing\n(1)]
    P --> C[CNN Model\n(1, 2)]
    C --> PA[Posture Analysis\n(2, 4)]
    PA --> SR[Stroke Recognition\n(3)]
    SR --> F[Feedback\n(4)]
    F --> A[Swim Coach App\n(3, 4)]
    A --> P

    %% Styling
    style P fill:#ADD8E6,stroke:#000,stroke-width:1px
    style C fill:#FF9999,stroke:#000,stroke-width:1px
    style PA fill:#90EE90,stroke:#000,stroke-width:1px
    style SR fill:#90EE90,stroke:#000,stroke-width:1px
    style F fill:#ADD8E6,stroke:#000,stroke-width:1px
    style A fill:#ADD8E6,stroke:#000,stroke-width:1px
