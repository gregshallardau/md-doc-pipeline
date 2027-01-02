---
title: Multi-page diagram stress test
---

# Multi-page diagram stress test

Diagrams that do not fit on one page: different heights, different starting positions on the page, cuts that fall
through subgraphs, loops and fan-outs, very large and very wide diagrams, other diagram types, landscape sections and
containers. Quote the ID (for example **M12**) with feedback. Check each case in both the PDF and the Word file.


# 1. Height ladder, each starting at the top of a page

<!-- pagebreak -->

## M1 · Linear chain of 8 nodes (top-down)

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
```

<!-- pagebreak -->

## M2 · Linear chain of 14 nodes (top-down)

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
```

<!-- pagebreak -->

## M3 · Linear chain of 20 nodes (top-down)

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
```

<!-- pagebreak -->

## M4 · Linear chain of 28 nodes (top-down)

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
    s25[Step 25] --> s26[Step 26]
    s26[Step 26] --> s27[Step 27]
    s27[Step 27] --> s28[Step 28]
```

<!-- pagebreak -->

## M5 · Linear chain of 40 nodes (top-down)

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
    s25[Step 25] --> s26[Step 26]
    s26[Step 26] --> s27[Step 27]
    s27[Step 27] --> s28[Step 28]
    s28[Step 28] --> s29[Step 29]
    s29[Step 29] --> s30[Step 30]
    s30[Step 30] --> s31[Step 31]
    s31[Step 31] --> s32[Step 32]
    s32[Step 32] --> s33[Step 33]
    s33[Step 33] --> s34[Step 34]
    s34[Step 34] --> s35[Step 35]
    s35[Step 35] --> s36[Step 36]
    s36[Step 36] --> s37[Step 37]
    s37[Step 37] --> s38[Step 38]
    s38[Step 38] --> s39[Step 39]
    s39[Step 39] --> s40[Step 40]
```

<!-- pagebreak -->

## M6 · Linear chain of 60 nodes (top-down)

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
    s25[Step 25] --> s26[Step 26]
    s26[Step 26] --> s27[Step 27]
    s27[Step 27] --> s28[Step 28]
    s28[Step 28] --> s29[Step 29]
    s29[Step 29] --> s30[Step 30]
    s30[Step 30] --> s31[Step 31]
    s31[Step 31] --> s32[Step 32]
    s32[Step 32] --> s33[Step 33]
    s33[Step 33] --> s34[Step 34]
    s34[Step 34] --> s35[Step 35]
    s35[Step 35] --> s36[Step 36]
    s36[Step 36] --> s37[Step 37]
    s37[Step 37] --> s38[Step 38]
    s38[Step 38] --> s39[Step 39]
    s39[Step 39] --> s40[Step 40]
    s40[Step 40] --> s41[Step 41]
    s41[Step 41] --> s42[Step 42]
    s42[Step 42] --> s43[Step 43]
    s43[Step 43] --> s44[Step 44]
    s44[Step 44] --> s45[Step 45]
    s45[Step 45] --> s46[Step 46]
    s46[Step 46] --> s47[Step 47]
    s47[Step 47] --> s48[Step 48]
    s48[Step 48] --> s49[Step 49]
    s49[Step 49] --> s50[Step 50]
    s50[Step 50] --> s51[Step 51]
    s51[Step 51] --> s52[Step 52]
    s52[Step 52] --> s53[Step 53]
    s53[Step 53] --> s54[Step 54]
    s54[Step 54] --> s55[Step 55]
    s55[Step 55] --> s56[Step 56]
    s56[Step 56] --> s57[Step 57]
    s57[Step 57] --> s58[Step 58]
    s58[Step 58] --> s59[Step 59]
    s59[Step 59] --> s60[Step 60]
```

# 2. Same diagram, different starting offsets

<!-- pagebreak -->

## M7 · Same 18-node flow, starting after 0 filler paragraphs

```mermaid
flowchart TD
    A[Receive request] --> B{Valid?}
    B -->|Yes| C[Authenticate]
    B -->|No| X[Reject]
    C --> D{Authorised?}
    D -->|Yes| E[Load account]
    D -->|No| X
    E --> F[Check limits]
    F --> G{Within limit?}
    G -->|Yes| H[Reserve funds]
    G -->|No| I[Request approval]
    I --> J{Approved?}
    J -->|Yes| H
    J -->|No| X
    H --> K[Write ledger]
    K --> L[Publish event]
    L --> M[Send receipt]
    M --> N[Update analytics]
    N --> O[Archive record]
    O --> P[Close request]
    X --> Q[Log rejection] --> R[Notify caller] --> P
```

<!-- pagebreak -->

## M8 · Same 18-node flow, starting after 3 filler paragraphs

Filler paragraph 1: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 2: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 3: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

```mermaid
flowchart TD
    A[Receive request] --> B{Valid?}
    B -->|Yes| C[Authenticate]
    B -->|No| X[Reject]
    C --> D{Authorised?}
    D -->|Yes| E[Load account]
    D -->|No| X
    E --> F[Check limits]
    F --> G{Within limit?}
    G -->|Yes| H[Reserve funds]
    G -->|No| I[Request approval]
    I --> J{Approved?}
    J -->|Yes| H
    J -->|No| X
    H --> K[Write ledger]
    K --> L[Publish event]
    L --> M[Send receipt]
    M --> N[Update analytics]
    N --> O[Archive record]
    O --> P[Close request]
    X --> Q[Log rejection] --> R[Notify caller] --> P
```

<!-- pagebreak -->

## M9 · Same 18-node flow, starting after 6 filler paragraphs

Filler paragraph 1: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 2: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 3: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 4: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 5: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 6: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

```mermaid
flowchart TD
    A[Receive request] --> B{Valid?}
    B -->|Yes| C[Authenticate]
    B -->|No| X[Reject]
    C --> D{Authorised?}
    D -->|Yes| E[Load account]
    D -->|No| X
    E --> F[Check limits]
    F --> G{Within limit?}
    G -->|Yes| H[Reserve funds]
    G -->|No| I[Request approval]
    I --> J{Approved?}
    J -->|Yes| H
    J -->|No| X
    H --> K[Write ledger]
    K --> L[Publish event]
    L --> M[Send receipt]
    M --> N[Update analytics]
    N --> O[Archive record]
    O --> P[Close request]
    X --> Q[Log rejection] --> R[Notify caller] --> P
```

<!-- pagebreak -->

## M10 · Same 18-node flow, starting after 9 filler paragraphs

Filler paragraph 1: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 2: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 3: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 4: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 5: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 6: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 7: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 8: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 9: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

```mermaid
flowchart TD
    A[Receive request] --> B{Valid?}
    B -->|Yes| C[Authenticate]
    B -->|No| X[Reject]
    C --> D{Authorised?}
    D -->|Yes| E[Load account]
    D -->|No| X
    E --> F[Check limits]
    F --> G{Within limit?}
    G -->|Yes| H[Reserve funds]
    G -->|No| I[Request approval]
    I --> J{Approved?}
    J -->|Yes| H
    J -->|No| X
    H --> K[Write ledger]
    K --> L[Publish event]
    L --> M[Send receipt]
    M --> N[Update analytics]
    N --> O[Archive record]
    O --> P[Close request]
    X --> Q[Log rejection] --> R[Notify caller] --> P
```

<!-- pagebreak -->

## M11 · Same 18-node flow, starting after 12 filler paragraphs

Filler paragraph 1: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 2: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 3: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 4: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 5: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 6: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 7: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 8: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 9: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 10: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 11: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 12: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

```mermaid
flowchart TD
    A[Receive request] --> B{Valid?}
    B -->|Yes| C[Authenticate]
    B -->|No| X[Reject]
    C --> D{Authorised?}
    D -->|Yes| E[Load account]
    D -->|No| X
    E --> F[Check limits]
    F --> G{Within limit?}
    G -->|Yes| H[Reserve funds]
    G -->|No| I[Request approval]
    I --> J{Approved?}
    J -->|Yes| H
    J -->|No| X
    H --> K[Write ledger]
    K --> L[Publish event]
    L --> M[Send receipt]
    M --> N[Update analytics]
    N --> O[Archive record]
    O --> P[Close request]
    X --> Q[Log rejection] --> R[Notify caller] --> P
```

<!-- pagebreak -->

## M12 · Same 18-node flow, starting after 15 filler paragraphs

Filler paragraph 1: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 2: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 3: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 4: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 5: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 6: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 7: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 8: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 9: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 10: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 11: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 12: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 13: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 14: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 15: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

```mermaid
flowchart TD
    A[Receive request] --> B{Valid?}
    B -->|Yes| C[Authenticate]
    B -->|No| X[Reject]
    C --> D{Authorised?}
    D -->|Yes| E[Load account]
    D -->|No| X
    E --> F[Check limits]
    F --> G{Within limit?}
    G -->|Yes| H[Reserve funds]
    G -->|No| I[Request approval]
    I --> J{Approved?}
    J -->|Yes| H
    J -->|No| X
    H --> K[Write ledger]
    K --> L[Publish event]
    L --> M[Send receipt]
    M --> N[Update analytics]
    N --> O[Archive record]
    O --> P[Close request]
    X --> Q[Log rejection] --> R[Notify caller] --> P
```

# 3. Cuts through subgraphs, loops and fan-outs

<!-- pagebreak -->

## M13 · One tall subgraph (22 steps) with entry and exit

```mermaid
flowchart TD
    In[Enter] --> a1
    subgraph Inner
        a1[Inner step 1] --> a2[Inner step 2]
        a2[Inner step 2] --> a3[Inner step 3]
        a3[Inner step 3] --> a4[Inner step 4]
        a4[Inner step 4] --> a5[Inner step 5]
        a5[Inner step 5] --> a6[Inner step 6]
        a6[Inner step 6] --> a7[Inner step 7]
        a7[Inner step 7] --> a8[Inner step 8]
        a8[Inner step 8] --> a9[Inner step 9]
        a9[Inner step 9] --> a10[Inner step 10]
        a10[Inner step 10] --> a11[Inner step 11]
        a11[Inner step 11] --> a12[Inner step 12]
        a12[Inner step 12] --> a13[Inner step 13]
        a13[Inner step 13] --> a14[Inner step 14]
        a14[Inner step 14] --> a15[Inner step 15]
        a15[Inner step 15] --> a16[Inner step 16]
        a16[Inner step 16] --> a17[Inner step 17]
        a17[Inner step 17] --> a18[Inner step 18]
        a18[Inner step 18] --> a19[Inner step 19]
        a19[Inner step 19] --> a20[Inner step 20]
        a20[Inner step 20] --> a21[Inner step 21]
        a21[Inner step 21] --> a22[Inner step 22]
    end
    a22 --> Out[Exit]
```

<!-- pagebreak -->

## M14 · Four tall subgraphs stacked, linked in order

```mermaid
flowchart TD
    subgraph Phase one
        p1[Phase one step 1] --> p2[Phase one step 2]
        p2[Phase one step 2] --> p3[Phase one step 3]
        p3[Phase one step 3] --> p4[Phase one step 4]
        p4[Phase one step 4] --> p5[Phase one step 5]
        p5[Phase one step 5] --> p6[Phase one step 6]
        p6[Phase one step 6] --> p7[Phase one step 7]
        p7[Phase one step 7] --> p8[Phase one step 8]
        p8[Phase one step 8] --> p9[Phase one step 9]
    end
    subgraph Phase two
        q1[Phase two step 1] --> q2[Phase two step 2]
        q2[Phase two step 2] --> q3[Phase two step 3]
        q3[Phase two step 3] --> q4[Phase two step 4]
        q4[Phase two step 4] --> q5[Phase two step 5]
        q5[Phase two step 5] --> q6[Phase two step 6]
        q6[Phase two step 6] --> q7[Phase two step 7]
        q7[Phase two step 7] --> q8[Phase two step 8]
        q8[Phase two step 8] --> q9[Phase two step 9]
    end
    subgraph Phase three
        r1[Phase three step 1] --> r2[Phase three step 2]
        r2[Phase three step 2] --> r3[Phase three step 3]
        r3[Phase three step 3] --> r4[Phase three step 4]
        r4[Phase three step 4] --> r5[Phase three step 5]
        r5[Phase three step 5] --> r6[Phase three step 6]
        r6[Phase three step 6] --> r7[Phase three step 7]
        r7[Phase three step 7] --> r8[Phase three step 8]
        r8[Phase three step 8] --> r9[Phase three step 9]
    end
    subgraph Phase four
        t1[Phase four step 1] --> t2[Phase four step 2]
        t2[Phase four step 2] --> t3[Phase four step 3]
        t3[Phase four step 3] --> t4[Phase four step 4]
        t4[Phase four step 4] --> t5[Phase four step 5]
        t5[Phase four step 5] --> t6[Phase four step 6]
        t6[Phase four step 6] --> t7[Phase four step 7]
        t7[Phase four step 7] --> t8[Phase four step 8]
        t8[Phase four step 8] --> t9[Phase four step 9]
    end
    p9 --> q1
    q9 --> r1
    r9 --> t1
```

<!-- pagebreak -->

## M15 · Loop that spans the whole diagram (back edge from last to first)

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
    s25[Step 25] --> s26[Step 26]
    s26[Step 26] --> s27[Step 27]
    s27[Step 27] --> s28[Step 28]
    s28[Step 28] --> s29[Step 29]
    s29[Step 29] --> s30[Step 30]
    s30 -->|start over| s1
```

<!-- pagebreak -->

## M16 · Several long back edges to different earlier nodes

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
    s25[Step 25] --> s26[Step 26]
    s26[Step 26] --> s27[Step 27]
    s27[Step 27] --> s28[Step 28]
    s28[Step 28] --> s29[Step 29]
    s29[Step 29] --> s30[Step 30]
    s30 -->|retry from top| s1
    s24 -->|redo| s10
    s18 -->|rework| s6
    s12 -->|recheck| s3
```

<!-- pagebreak -->

## M17 · Skip edges that jump far forward

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
    s25[Step 25] --> s26[Step 26]
    s26[Step 26] --> s27[Step 27]
    s27[Step 27] --> s28[Step 28]
    s28[Step 28] --> s29[Step 29]
    s29[Step 29] --> s30[Step 30]
    s2 -->|fast track| s28
    s5 -->|skip| s20
    s9 -.->|optional| s25
```

<!-- pagebreak -->

## M18 · Binary decision tree, 6 levels (63 nodes)

```mermaid
flowchart TD
    n1{Q1?} -->|Yes| n2{Q2?}
    n1 -->|No| n3{Q3?}
    n2{Q2?} -->|Yes| n4{Q4?}
    n2 -->|No| n5{Q5?}
    n3{Q3?} -->|Yes| n6{Q6?}
    n3 -->|No| n7{Q7?}
    n4{Q4?} -->|Yes| n8{Q8?}
    n4 -->|No| n9{Q9?}
    n5{Q5?} -->|Yes| n10{Q10?}
    n5 -->|No| n11{Q11?}
    n6{Q6?} -->|Yes| n12{Q12?}
    n6 -->|No| n13{Q13?}
    n7{Q7?} -->|Yes| n14{Q14?}
    n7 -->|No| n15{Q15?}
    n8{Q8?} -->|Yes| n16{Q16?}
    n8 -->|No| n17{Q17?}
    n9{Q9?} -->|Yes| n18{Q18?}
    n9 -->|No| n19{Q19?}
    n10{Q10?} -->|Yes| n20{Q20?}
    n10 -->|No| n21{Q21?}
    n11{Q11?} -->|Yes| n22{Q22?}
    n11 -->|No| n23{Q23?}
    n12{Q12?} -->|Yes| n24{Q24?}
    n12 -->|No| n25{Q25?}
    n13{Q13?} -->|Yes| n26{Q26?}
    n13 -->|No| n27{Q27?}
    n14{Q14?} -->|Yes| n28{Q28?}
    n14 -->|No| n29{Q29?}
    n15{Q15?} -->|Yes| n30{Q30?}
    n15 -->|No| n31{Q31?}
    n16{Q16?} -->|Yes| n32[Outcome 32]
    n16 -->|No| n33[Outcome 33]
    n17{Q17?} -->|Yes| n34[Outcome 34]
    n17 -->|No| n35[Outcome 35]
    n18{Q18?} -->|Yes| n36[Outcome 36]
    n18 -->|No| n37[Outcome 37]
    n19{Q19?} -->|Yes| n38[Outcome 38]
    n19 -->|No| n39[Outcome 39]
    n20{Q20?} -->|Yes| n40[Outcome 40]
    n20 -->|No| n41[Outcome 41]
    n21{Q21?} -->|Yes| n42[Outcome 42]
    n21 -->|No| n43[Outcome 43]
    n22{Q22?} -->|Yes| n44[Outcome 44]
    n22 -->|No| n45[Outcome 45]
    n23{Q23?} -->|Yes| n46[Outcome 46]
    n23 -->|No| n47[Outcome 47]
    n24{Q24?} -->|Yes| n48[Outcome 48]
    n24 -->|No| n49[Outcome 49]
    n25{Q25?} -->|Yes| n50[Outcome 50]
    n25 -->|No| n51[Outcome 51]
    n26{Q26?} -->|Yes| n52[Outcome 52]
    n26 -->|No| n53[Outcome 53]
    n27{Q27?} -->|Yes| n54[Outcome 54]
    n27 -->|No| n55[Outcome 55]
    n28{Q28?} -->|Yes| n56[Outcome 56]
    n28 -->|No| n57[Outcome 57]
    n29{Q29?} -->|Yes| n58[Outcome 58]
    n29 -->|No| n59[Outcome 59]
    n30{Q30?} -->|Yes| n60[Outcome 60]
    n30 -->|No| n61[Outcome 61]
    n31{Q31?} -->|Yes| n62[Outcome 62]
    n31 -->|No| n63[Outcome 63]
```

<!-- pagebreak -->

## M19 · Fan-out then long parallel chains (8 lanes of 12)

```mermaid
flowchart TD
    Start([Start])
    Start --> L1_1[Lane 1 step 1]
    L1_1[Lane 1 step 1] --> L1_2[Lane 1 step 2]
    L1_2[Lane 1 step 2] --> L1_3[Lane 1 step 3]
    L1_3[Lane 1 step 3] --> L1_4[Lane 1 step 4]
    L1_4[Lane 1 step 4] --> L1_5[Lane 1 step 5]
    L1_5[Lane 1 step 5] --> L1_6[Lane 1 step 6]
    L1_6[Lane 1 step 6] --> L1_7[Lane 1 step 7]
    L1_7[Lane 1 step 7] --> L1_8[Lane 1 step 8]
    L1_8[Lane 1 step 8] --> L1_9[Lane 1 step 9]
    L1_9[Lane 1 step 9] --> L1_10[Lane 1 step 10]
    L1_10[Lane 1 step 10] --> L1_11[Lane 1 step 11]
    L1_11[Lane 1 step 11] --> L1_12[Lane 1 step 12]
    L1_12 --> Join([Join])
    Start --> L2_1[Lane 2 step 1]
    L2_1[Lane 2 step 1] --> L2_2[Lane 2 step 2]
    L2_2[Lane 2 step 2] --> L2_3[Lane 2 step 3]
    L2_3[Lane 2 step 3] --> L2_4[Lane 2 step 4]
    L2_4[Lane 2 step 4] --> L2_5[Lane 2 step 5]
    L2_5[Lane 2 step 5] --> L2_6[Lane 2 step 6]
    L2_6[Lane 2 step 6] --> L2_7[Lane 2 step 7]
    L2_7[Lane 2 step 7] --> L2_8[Lane 2 step 8]
    L2_8[Lane 2 step 8] --> L2_9[Lane 2 step 9]
    L2_9[Lane 2 step 9] --> L2_10[Lane 2 step 10]
    L2_10[Lane 2 step 10] --> L2_11[Lane 2 step 11]
    L2_11[Lane 2 step 11] --> L2_12[Lane 2 step 12]
    L2_12 --> Join([Join])
    Start --> L3_1[Lane 3 step 1]
    L3_1[Lane 3 step 1] --> L3_2[Lane 3 step 2]
    L3_2[Lane 3 step 2] --> L3_3[Lane 3 step 3]
    L3_3[Lane 3 step 3] --> L3_4[Lane 3 step 4]
    L3_4[Lane 3 step 4] --> L3_5[Lane 3 step 5]
    L3_5[Lane 3 step 5] --> L3_6[Lane 3 step 6]
    L3_6[Lane 3 step 6] --> L3_7[Lane 3 step 7]
    L3_7[Lane 3 step 7] --> L3_8[Lane 3 step 8]
    L3_8[Lane 3 step 8] --> L3_9[Lane 3 step 9]
    L3_9[Lane 3 step 9] --> L3_10[Lane 3 step 10]
    L3_10[Lane 3 step 10] --> L3_11[Lane 3 step 11]
    L3_11[Lane 3 step 11] --> L3_12[Lane 3 step 12]
    L3_12 --> Join([Join])
    Start --> L4_1[Lane 4 step 1]
    L4_1[Lane 4 step 1] --> L4_2[Lane 4 step 2]
    L4_2[Lane 4 step 2] --> L4_3[Lane 4 step 3]
    L4_3[Lane 4 step 3] --> L4_4[Lane 4 step 4]
    L4_4[Lane 4 step 4] --> L4_5[Lane 4 step 5]
    L4_5[Lane 4 step 5] --> L4_6[Lane 4 step 6]
    L4_6[Lane 4 step 6] --> L4_7[Lane 4 step 7]
    L4_7[Lane 4 step 7] --> L4_8[Lane 4 step 8]
    L4_8[Lane 4 step 8] --> L4_9[Lane 4 step 9]
    L4_9[Lane 4 step 9] --> L4_10[Lane 4 step 10]
    L4_10[Lane 4 step 10] --> L4_11[Lane 4 step 11]
    L4_11[Lane 4 step 11] --> L4_12[Lane 4 step 12]
    L4_12 --> Join([Join])
    Start --> L5_1[Lane 5 step 1]
    L5_1[Lane 5 step 1] --> L5_2[Lane 5 step 2]
    L5_2[Lane 5 step 2] --> L5_3[Lane 5 step 3]
    L5_3[Lane 5 step 3] --> L5_4[Lane 5 step 4]
    L5_4[Lane 5 step 4] --> L5_5[Lane 5 step 5]
    L5_5[Lane 5 step 5] --> L5_6[Lane 5 step 6]
    L5_6[Lane 5 step 6] --> L5_7[Lane 5 step 7]
    L5_7[Lane 5 step 7] --> L5_8[Lane 5 step 8]
    L5_8[Lane 5 step 8] --> L5_9[Lane 5 step 9]
    L5_9[Lane 5 step 9] --> L5_10[Lane 5 step 10]
    L5_10[Lane 5 step 10] --> L5_11[Lane 5 step 11]
    L5_11[Lane 5 step 11] --> L5_12[Lane 5 step 12]
    L5_12 --> Join([Join])
    Start --> L6_1[Lane 6 step 1]
    L6_1[Lane 6 step 1] --> L6_2[Lane 6 step 2]
    L6_2[Lane 6 step 2] --> L6_3[Lane 6 step 3]
    L6_3[Lane 6 step 3] --> L6_4[Lane 6 step 4]
    L6_4[Lane 6 step 4] --> L6_5[Lane 6 step 5]
    L6_5[Lane 6 step 5] --> L6_6[Lane 6 step 6]
    L6_6[Lane 6 step 6] --> L6_7[Lane 6 step 7]
    L6_7[Lane 6 step 7] --> L6_8[Lane 6 step 8]
    L6_8[Lane 6 step 8] --> L6_9[Lane 6 step 9]
    L6_9[Lane 6 step 9] --> L6_10[Lane 6 step 10]
    L6_10[Lane 6 step 10] --> L6_11[Lane 6 step 11]
    L6_11[Lane 6 step 11] --> L6_12[Lane 6 step 12]
    L6_12 --> Join([Join])
    Start --> L7_1[Lane 7 step 1]
    L7_1[Lane 7 step 1] --> L7_2[Lane 7 step 2]
    L7_2[Lane 7 step 2] --> L7_3[Lane 7 step 3]
    L7_3[Lane 7 step 3] --> L7_4[Lane 7 step 4]
    L7_4[Lane 7 step 4] --> L7_5[Lane 7 step 5]
    L7_5[Lane 7 step 5] --> L7_6[Lane 7 step 6]
    L7_6[Lane 7 step 6] --> L7_7[Lane 7 step 7]
    L7_7[Lane 7 step 7] --> L7_8[Lane 7 step 8]
    L7_8[Lane 7 step 8] --> L7_9[Lane 7 step 9]
    L7_9[Lane 7 step 9] --> L7_10[Lane 7 step 10]
    L7_10[Lane 7 step 10] --> L7_11[Lane 7 step 11]
    L7_11[Lane 7 step 11] --> L7_12[Lane 7 step 12]
    L7_12 --> Join([Join])
    Start --> L8_1[Lane 8 step 1]
    L8_1[Lane 8 step 1] --> L8_2[Lane 8 step 2]
    L8_2[Lane 8 step 2] --> L8_3[Lane 8 step 3]
    L8_3[Lane 8 step 3] --> L8_4[Lane 8 step 4]
    L8_4[Lane 8 step 4] --> L8_5[Lane 8 step 5]
    L8_5[Lane 8 step 5] --> L8_6[Lane 8 step 6]
    L8_6[Lane 8 step 6] --> L8_7[Lane 8 step 7]
    L8_7[Lane 8 step 7] --> L8_8[Lane 8 step 8]
    L8_8[Lane 8 step 8] --> L8_9[Lane 8 step 9]
    L8_9[Lane 8 step 9] --> L8_10[Lane 8 step 10]
    L8_10[Lane 8 step 10] --> L8_11[Lane 8 step 11]
    L8_11[Lane 8 step 11] --> L8_12[Lane 8 step 12]
    L8_12 --> Join([Join])
```

# 4. Larger than two pages

<!-- pagebreak -->

## M20 · 90-node chain

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
    s25[Step 25] --> s26[Step 26]
    s26[Step 26] --> s27[Step 27]
    s27[Step 27] --> s28[Step 28]
    s28[Step 28] --> s29[Step 29]
    s29[Step 29] --> s30[Step 30]
    s30[Step 30] --> s31[Step 31]
    s31[Step 31] --> s32[Step 32]
    s32[Step 32] --> s33[Step 33]
    s33[Step 33] --> s34[Step 34]
    s34[Step 34] --> s35[Step 35]
    s35[Step 35] --> s36[Step 36]
    s36[Step 36] --> s37[Step 37]
    s37[Step 37] --> s38[Step 38]
    s38[Step 38] --> s39[Step 39]
    s39[Step 39] --> s40[Step 40]
    s40[Step 40] --> s41[Step 41]
    s41[Step 41] --> s42[Step 42]
    s42[Step 42] --> s43[Step 43]
    s43[Step 43] --> s44[Step 44]
    s44[Step 44] --> s45[Step 45]
    s45[Step 45] --> s46[Step 46]
    s46[Step 46] --> s47[Step 47]
    s47[Step 47] --> s48[Step 48]
    s48[Step 48] --> s49[Step 49]
    s49[Step 49] --> s50[Step 50]
    s50[Step 50] --> s51[Step 51]
    s51[Step 51] --> s52[Step 52]
    s52[Step 52] --> s53[Step 53]
    s53[Step 53] --> s54[Step 54]
    s54[Step 54] --> s55[Step 55]
    s55[Step 55] --> s56[Step 56]
    s56[Step 56] --> s57[Step 57]
    s57[Step 57] --> s58[Step 58]
    s58[Step 58] --> s59[Step 59]
    s59[Step 59] --> s60[Step 60]
    s60[Step 60] --> s61[Step 61]
    s61[Step 61] --> s62[Step 62]
    s62[Step 62] --> s63[Step 63]
    s63[Step 63] --> s64[Step 64]
    s64[Step 64] --> s65[Step 65]
    s65[Step 65] --> s66[Step 66]
    s66[Step 66] --> s67[Step 67]
    s67[Step 67] --> s68[Step 68]
    s68[Step 68] --> s69[Step 69]
    s69[Step 69] --> s70[Step 70]
    s70[Step 70] --> s71[Step 71]
    s71[Step 71] --> s72[Step 72]
    s72[Step 72] --> s73[Step 73]
    s73[Step 73] --> s74[Step 74]
    s74[Step 74] --> s75[Step 75]
    s75[Step 75] --> s76[Step 76]
    s76[Step 76] --> s77[Step 77]
    s77[Step 77] --> s78[Step 78]
    s78[Step 78] --> s79[Step 79]
    s79[Step 79] --> s80[Step 80]
    s80[Step 80] --> s81[Step 81]
    s81[Step 81] --> s82[Step 82]
    s82[Step 82] --> s83[Step 83]
    s83[Step 83] --> s84[Step 84]
    s84[Step 84] --> s85[Step 85]
    s85[Step 85] --> s86[Step 86]
    s86[Step 86] --> s87[Step 87]
    s87[Step 87] --> s88[Step 88]
    s88[Step 88] --> s89[Step 89]
    s89[Step 89] --> s90[Step 90]
```

<!-- pagebreak -->

## M21 · 80-node realistic process with decisions and loops

```mermaid
flowchart TD
    S([Start]) --> t1
    t1[Task 1] --> d1{Check 1 ok?}
    d1 -->|Yes| t2[Task 2]
    d1 -->|No| f1[Fix 1]
    f1 --> t1
    t2[Task 2] --> d2{Check 2 ok?}
    d2 -->|Yes| t3[Task 3]
    d2 -->|No| f2[Fix 2]
    f2 --> t2
    t3[Task 3] --> d3{Check 3 ok?}
    d3 -->|Yes| t4[Task 4]
    d3 -->|No| f3[Fix 3]
    f3 --> t3
    t4[Task 4] --> d4{Check 4 ok?}
    d4 -->|Yes| t5[Task 5]
    d4 -->|No| f4[Fix 4]
    f4 --> t4
    t5[Task 5] --> d5{Check 5 ok?}
    d5 -->|Yes| t6[Task 6]
    d5 -->|No| f5[Fix 5]
    f5 --> t5
    t6[Task 6] --> d6{Check 6 ok?}
    d6 -->|Yes| t7[Task 7]
    d6 -->|No| f6[Fix 6]
    f6 --> t6
    t7[Task 7] --> d7{Check 7 ok?}
    d7 -->|Yes| t8[Task 8]
    d7 -->|No| f7[Fix 7]
    f7 --> t7
    t8[Task 8] --> d8{Check 8 ok?}
    d8 -->|Yes| t9[Task 9]
    d8 -->|No| f8[Fix 8]
    f8 --> t8
    t9[Task 9] --> d9{Check 9 ok?}
    d9 -->|Yes| t10[Task 10]
    d9 -->|No| f9[Fix 9]
    f9 --> t9
    t10[Task 10] --> d10{Check 10 ok?}
    d10 -->|Yes| t11[Task 11]
    d10 -->|No| f10[Fix 10]
    f10 --> t10
    t11[Task 11] --> d11{Check 11 ok?}
    d11 -->|Yes| t12[Task 12]
    d11 -->|No| f11[Fix 11]
    f11 --> t11
    t12[Task 12] --> d12{Check 12 ok?}
    d12 -->|Yes| t13[Task 13]
    d12 -->|No| f12[Fix 12]
    f12 --> t12
    t13[Task 13] --> d13{Check 13 ok?}
    d13 -->|Yes| t14[Task 14]
    d13 -->|No| f13[Fix 13]
    f13 --> t13
    t14[Task 14] --> d14{Check 14 ok?}
    d14 -->|Yes| t15[Task 15]
    d14 -->|No| f14[Fix 14]
    f14 --> t14
    t15[Task 15] --> d15{Check 15 ok?}
    d15 -->|Yes| t16[Task 16]
    d15 -->|No| f15[Fix 15]
    f15 --> t15
    t16[Task 16] --> d16{Check 16 ok?}
    d16 -->|Yes| t17[Task 17]
    d16 -->|No| f16[Fix 16]
    f16 --> t16
    t17[Task 17] --> d17{Check 17 ok?}
    d17 -->|Yes| t18[Task 18]
    d17 -->|No| f17[Fix 17]
    f17 --> t17
    t18[Task 18] --> d18{Check 18 ok?}
    d18 -->|Yes| t19[Task 19]
    d18 -->|No| f18[Fix 18]
    f18 --> t18
    t19[Task 19] --> d19{Check 19 ok?}
    d19 -->|Yes| t20[Task 20]
    d19 -->|No| f19[Fix 19]
    f19 --> t19
    t20[Task 20] --> d20{Check 20 ok?}
    d20 -->|Yes| t21[Task 21]
    d20 -->|No| f20[Fix 20]
    f20 --> t20
    t21[Task 21] --> d21{Check 21 ok?}
    d21 -->|Yes| t22[Task 22]
    d21 -->|No| f21[Fix 21]
    f21 --> t21
    t22[Task 22] --> d22{Check 22 ok?}
    d22 -->|Yes| t23[Task 23]
    d22 -->|No| f22[Fix 22]
    f22 --> t22
    t23[Task 23] --> d23{Check 23 ok?}
    d23 -->|Yes| t24[Task 24]
    d23 -->|No| f23[Fix 23]
    f23 --> t23
    t24[Task 24] --> d24{Check 24 ok?}
    d24 -->|Yes| t25[Task 25]
    d24 -->|No| f24[Fix 24]
    f24 --> t24
    t25[Task 25] --> d25{Check 25 ok?}
    d25 -->|Yes| t26[Task 26]
    d25 -->|No| f25[Fix 25]
    f25 --> t25
    t26[Task 26] --> d26{Check 26 ok?}
    d26 -->|Yes| t27[Task 27]
    d26 -->|No| f26[Fix 26]
    f26 --> t26
    t27[Task 27] --> E([End])
```

# 5. Wide diagrams

<!-- pagebreak -->

## M22 · 30-node left-to-right chain

```mermaid
flowchart LR
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
    s25[Step 25] --> s26[Step 26]
    s26[Step 26] --> s27[Step 27]
    s27[Step 27] --> s28[Step 28]
    s28[Step 28] --> s29[Step 29]
    s29[Step 29] --> s30[Step 30]
```

<!-- pagebreak -->

## M23 · Left-to-right, 6 lanes of 10

```mermaid
flowchart LR
    Start([Start])
    Start --> L1_1[Lane 1 step 1]
    L1_1[Lane 1 step 1] --> L1_2[Lane 1 step 2]
    L1_2[Lane 1 step 2] --> L1_3[Lane 1 step 3]
    L1_3[Lane 1 step 3] --> L1_4[Lane 1 step 4]
    L1_4[Lane 1 step 4] --> L1_5[Lane 1 step 5]
    L1_5[Lane 1 step 5] --> L1_6[Lane 1 step 6]
    L1_6[Lane 1 step 6] --> L1_7[Lane 1 step 7]
    L1_7[Lane 1 step 7] --> L1_8[Lane 1 step 8]
    L1_8[Lane 1 step 8] --> L1_9[Lane 1 step 9]
    L1_9[Lane 1 step 9] --> L1_10[Lane 1 step 10]
    L1_10 --> Join([Join])
    Start --> L2_1[Lane 2 step 1]
    L2_1[Lane 2 step 1] --> L2_2[Lane 2 step 2]
    L2_2[Lane 2 step 2] --> L2_3[Lane 2 step 3]
    L2_3[Lane 2 step 3] --> L2_4[Lane 2 step 4]
    L2_4[Lane 2 step 4] --> L2_5[Lane 2 step 5]
    L2_5[Lane 2 step 5] --> L2_6[Lane 2 step 6]
    L2_6[Lane 2 step 6] --> L2_7[Lane 2 step 7]
    L2_7[Lane 2 step 7] --> L2_8[Lane 2 step 8]
    L2_8[Lane 2 step 8] --> L2_9[Lane 2 step 9]
    L2_9[Lane 2 step 9] --> L2_10[Lane 2 step 10]
    L2_10 --> Join([Join])
    Start --> L3_1[Lane 3 step 1]
    L3_1[Lane 3 step 1] --> L3_2[Lane 3 step 2]
    L3_2[Lane 3 step 2] --> L3_3[Lane 3 step 3]
    L3_3[Lane 3 step 3] --> L3_4[Lane 3 step 4]
    L3_4[Lane 3 step 4] --> L3_5[Lane 3 step 5]
    L3_5[Lane 3 step 5] --> L3_6[Lane 3 step 6]
    L3_6[Lane 3 step 6] --> L3_7[Lane 3 step 7]
    L3_7[Lane 3 step 7] --> L3_8[Lane 3 step 8]
    L3_8[Lane 3 step 8] --> L3_9[Lane 3 step 9]
    L3_9[Lane 3 step 9] --> L3_10[Lane 3 step 10]
    L3_10 --> Join([Join])
    Start --> L4_1[Lane 4 step 1]
    L4_1[Lane 4 step 1] --> L4_2[Lane 4 step 2]
    L4_2[Lane 4 step 2] --> L4_3[Lane 4 step 3]
    L4_3[Lane 4 step 3] --> L4_4[Lane 4 step 4]
    L4_4[Lane 4 step 4] --> L4_5[Lane 4 step 5]
    L4_5[Lane 4 step 5] --> L4_6[Lane 4 step 6]
    L4_6[Lane 4 step 6] --> L4_7[Lane 4 step 7]
    L4_7[Lane 4 step 7] --> L4_8[Lane 4 step 8]
    L4_8[Lane 4 step 8] --> L4_9[Lane 4 step 9]
    L4_9[Lane 4 step 9] --> L4_10[Lane 4 step 10]
    L4_10 --> Join([Join])
    Start --> L5_1[Lane 5 step 1]
    L5_1[Lane 5 step 1] --> L5_2[Lane 5 step 2]
    L5_2[Lane 5 step 2] --> L5_3[Lane 5 step 3]
    L5_3[Lane 5 step 3] --> L5_4[Lane 5 step 4]
    L5_4[Lane 5 step 4] --> L5_5[Lane 5 step 5]
    L5_5[Lane 5 step 5] --> L5_6[Lane 5 step 6]
    L5_6[Lane 5 step 6] --> L5_7[Lane 5 step 7]
    L5_7[Lane 5 step 7] --> L5_8[Lane 5 step 8]
    L5_8[Lane 5 step 8] --> L5_9[Lane 5 step 9]
    L5_9[Lane 5 step 9] --> L5_10[Lane 5 step 10]
    L5_10 --> Join([Join])
    Start --> L6_1[Lane 6 step 1]
    L6_1[Lane 6 step 1] --> L6_2[Lane 6 step 2]
    L6_2[Lane 6 step 2] --> L6_3[Lane 6 step 3]
    L6_3[Lane 6 step 3] --> L6_4[Lane 6 step 4]
    L6_4[Lane 6 step 4] --> L6_5[Lane 6 step 5]
    L6_5[Lane 6 step 5] --> L6_6[Lane 6 step 6]
    L6_6[Lane 6 step 6] --> L6_7[Lane 6 step 7]
    L6_7[Lane 6 step 7] --> L6_8[Lane 6 step 8]
    L6_8[Lane 6 step 8] --> L6_9[Lane 6 step 9]
    L6_9[Lane 6 step 9] --> L6_10[Lane 6 step 10]
    L6_10 --> Join([Join])
```

<!-- pagebreak -->

## M24 · `keep_direction`, 20 nodes left to right

```mermaid
%%{ mddoc: { keep_direction: true } }%%
flowchart LR
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
```

# 6. Other diagram types that grow tall

<!-- pagebreak -->

## M25 · Sequence diagram, 45 messages, 5 participants

```mermaid
sequenceDiagram
    participant A as Client
    participant B as Gateway
    participant C as Service
    participant D as Database
    participant E as Queue
    A->>B: Request 1
    B->>C: Forward 1
    C->>D: Query 1
    D-->>C: Rows 1
    C->>E: Event 1
    A->>B: Request 2
    B->>C: Forward 2
    C->>D: Query 2
    D-->>C: Rows 2
    C->>E: Event 2
    A->>B: Request 3
    B->>C: Forward 3
    C->>D: Query 3
    D-->>C: Rows 3
    C->>E: Event 3
    A->>B: Request 4
    B->>C: Forward 4
    C->>D: Query 4
    D-->>C: Rows 4
    C->>E: Event 4
    A->>B: Request 5
    B->>C: Forward 5
    C->>D: Query 5
    D-->>C: Rows 5
    C->>E: Event 5
    A->>B: Request 6
    B->>C: Forward 6
    C->>D: Query 6
    D-->>C: Rows 6
    C->>E: Event 6
    A->>B: Request 7
    B->>C: Forward 7
    C->>D: Query 7
    D-->>C: Rows 7
    C->>E: Event 7
    A->>B: Request 8
    B->>C: Forward 8
    C->>D: Query 8
    D-->>C: Rows 8
    C->>E: Event 8
    A->>B: Request 9
    B->>C: Forward 9
    C->>D: Query 9
    D-->>C: Rows 9
    C->>E: Event 9
```

<!-- pagebreak -->

## M26 · State diagram, 30 states in a chain with branches

```mermaid
stateDiagram-v2
    [*] --> S1
    S1 --> S2 : next 1
    S2 --> S3 : next 2
    S3 --> S4 : next 3
    S4 --> S5 : next 4
    S5 --> S6 : next 5
    S6 --> S7 : next 6
    S7 --> S8 : next 7
    S8 --> S9 : next 8
    S9 --> S10 : next 9
    S10 --> S11 : next 10
    S11 --> S12 : next 11
    S12 --> S13 : next 12
    S13 --> S14 : next 13
    S14 --> S15 : next 14
    S15 --> S16 : next 15
    S16 --> S17 : next 16
    S17 --> S18 : next 17
    S18 --> S19 : next 18
    S19 --> S20 : next 19
    S20 --> S21 : next 20
    S21 --> S22 : next 21
    S22 --> S23 : next 22
    S23 --> S24 : next 23
    S24 --> S25 : next 24
    S25 --> S26 : next 25
    S26 --> S27 : next 26
    S27 --> S28 : next 27
    S28 --> S29 : next 28
    S29 --> S30 : next 29
    S3 --> Err3 : fail
    Err3 --> S3 : retry
    S9 --> Err9 : fail
    Err9 --> S9 : retry
    S15 --> Err15 : fail
    Err15 --> S15 : retry
    S21 --> Err21 : fail
    Err21 --> S21 : retry
    S27 --> Err27 : fail
    Err27 --> S27 : retry
    S30 --> [*]
```

<!-- pagebreak -->

## M27 · ER diagram, 16 entities

```mermaid
erDiagram
    E1 ||--o{ E2 : rel1
    E2 ||--o{ E3 : rel2
    E3 ||--o{ E4 : rel3
    E4 ||--o{ E5 : rel4
    E5 ||--o{ E6 : rel5
    E6 ||--o{ E7 : rel6
    E7 ||--o{ E8 : rel7
    E8 ||--o{ E9 : rel8
    E9 ||--o{ E10 : rel9
    E10 ||--o{ E11 : rel10
    E11 ||--o{ E12 : rel11
    E12 ||--o{ E13 : rel12
    E13 ||--o{ E14 : rel13
    E14 ||--o{ E15 : rel14
    E15 ||--o{ E16 : rel15
    E1 {
        int id PK
        string name
        date created
    }
    E2 {
        int id PK
        string name
        date created
    }
    E3 {
        int id PK
        string name
        date created
    }
    E4 {
        int id PK
        string name
        date created
    }
    E5 {
        int id PK
        string name
        date created
    }
    E6 {
        int id PK
        string name
        date created
    }
    E7 {
        int id PK
        string name
        date created
    }
    E8 {
        int id PK
        string name
        date created
    }
    E9 {
        int id PK
        string name
        date created
    }
    E10 {
        int id PK
        string name
        date created
    }
    E11 {
        int id PK
        string name
        date created
    }
    E12 {
        int id PK
        string name
        date created
    }
    E13 {
        int id PK
        string name
        date created
    }
    E14 {
        int id PK
        string name
        date created
    }
    E15 {
        int id PK
        string name
        date created
    }
    E16 {
        int id PK
        string name
        date created
    }
```

<!-- pagebreak -->

## M28 · Gantt, 45 tasks in 9 sections

```mermaid
gantt
    title Long plan
    dateFormat YYYY-MM-DD
    section Phase 1
    Task 1.1 : id11, 2026-02-04, 6d
    Task 1.2 : id12, 2026-02-08, 7d
    Task 1.3 :crit, id13, 2026-02-12, 8d
    Task 1.4 : id14, 2026-02-16, 9d
    Task 1.5 : id15, 2026-02-20, 10d
    section Phase 2
    Task 2.1 : id21, 2026-03-04, 6d
    Task 2.2 : id22, 2026-03-08, 7d
    Task 2.3 :crit, id23, 2026-03-12, 8d
    Task 2.4 : id24, 2026-03-16, 9d
    Task 2.5 : id25, 2026-03-20, 10d
    section Phase 3
    Task 3.1 : id31, 2026-04-04, 6d
    Task 3.2 : id32, 2026-04-08, 7d
    Task 3.3 :crit, id33, 2026-04-12, 8d
    Task 3.4 : id34, 2026-04-16, 9d
    Task 3.5 : id35, 2026-04-20, 10d
    section Phase 4
    Task 4.1 : id41, 2026-05-04, 6d
    Task 4.2 : id42, 2026-05-08, 7d
    Task 4.3 :crit, id43, 2026-05-12, 8d
    Task 4.4 : id44, 2026-05-16, 9d
    Task 4.5 : id45, 2026-05-20, 10d
    section Phase 5
    Task 5.1 : id51, 2026-06-04, 6d
    Task 5.2 : id52, 2026-06-08, 7d
    Task 5.3 :crit, id53, 2026-06-12, 8d
    Task 5.4 : id54, 2026-06-16, 9d
    Task 5.5 : id55, 2026-06-20, 10d
    section Phase 6
    Task 6.1 : id61, 2026-07-04, 6d
    Task 6.2 : id62, 2026-07-08, 7d
    Task 6.3 :crit, id63, 2026-07-12, 8d
    Task 6.4 : id64, 2026-07-16, 9d
    Task 6.5 : id65, 2026-07-20, 10d
    section Phase 7
    Task 7.1 : id71, 2026-08-04, 6d
    Task 7.2 : id72, 2026-08-08, 7d
    Task 7.3 :crit, id73, 2026-08-12, 8d
    Task 7.4 : id74, 2026-08-16, 9d
    Task 7.5 : id75, 2026-08-20, 10d
    section Phase 8
    Task 8.1 : id81, 2026-09-04, 6d
    Task 8.2 : id82, 2026-09-08, 7d
    Task 8.3 :crit, id83, 2026-09-12, 8d
    Task 8.4 : id84, 2026-09-16, 9d
    Task 8.5 : id85, 2026-09-20, 10d
    section Phase 9
    Task 9.1 : id91, 2026-01-04, 6d
    Task 9.2 : id92, 2026-01-08, 7d
    Task 9.3 :crit, id93, 2026-01-12, 8d
    Task 9.4 : id94, 2026-01-16, 9d
    Task 9.5 : id95, 2026-01-20, 10d
```

<!-- pagebreak -->

## M29 · Class diagram, 14 classes

```mermaid
classDiagram
    class C1 {
        +int id
        +String name
        +run1() void
    }
    class C2 {
        +int id
        +String name
        +run2() void
    }
    class C3 {
        +int id
        +String name
        +run3() void
    }
    class C4 {
        +int id
        +String name
        +run4() void
    }
    class C5 {
        +int id
        +String name
        +run5() void
    }
    class C6 {
        +int id
        +String name
        +run6() void
    }
    class C7 {
        +int id
        +String name
        +run7() void
    }
    class C8 {
        +int id
        +String name
        +run8() void
    }
    class C9 {
        +int id
        +String name
        +run9() void
    }
    class C10 {
        +int id
        +String name
        +run10() void
    }
    class C11 {
        +int id
        +String name
        +run11() void
    }
    class C12 {
        +int id
        +String name
        +run12() void
    }
    class C13 {
        +int id
        +String name
        +run13() void
    }
    class C14 {
        +int id
        +String name
        +run14() void
    }
    C1 <|-- C2
    C2 *-- C3
    C3 <|-- C4
    C4 *-- C5
    C5 <|-- C6
    C6 *-- C7
    C7 <|-- C8
    C8 *-- C9
    C9 <|-- C10
    C10 *-- C11
    C11 <|-- C12
    C12 *-- C13
    C13 <|-- C14
```

<!-- pagebreak -->

## M30 · Mind map, 5 branches of 6

```mermaid
mindmap
  root((Programme))
    Workstream 1
      Deliverable 1.1 with a descriptive name
      Deliverable 1.2 with a descriptive name
      Deliverable 1.3 with a descriptive name
      Deliverable 1.4 with a descriptive name
      Deliverable 1.5 with a descriptive name
      Deliverable 1.6 with a descriptive name
    Workstream 2
      Deliverable 2.1 with a descriptive name
      Deliverable 2.2 with a descriptive name
      Deliverable 2.3 with a descriptive name
      Deliverable 2.4 with a descriptive name
      Deliverable 2.5 with a descriptive name
      Deliverable 2.6 with a descriptive name
    Workstream 3
      Deliverable 3.1 with a descriptive name
      Deliverable 3.2 with a descriptive name
      Deliverable 3.3 with a descriptive name
      Deliverable 3.4 with a descriptive name
      Deliverable 3.5 with a descriptive name
      Deliverable 3.6 with a descriptive name
    Workstream 4
      Deliverable 4.1 with a descriptive name
      Deliverable 4.2 with a descriptive name
      Deliverable 4.3 with a descriptive name
      Deliverable 4.4 with a descriptive name
      Deliverable 4.5 with a descriptive name
      Deliverable 4.6 with a descriptive name
    Workstream 5
      Deliverable 5.1 with a descriptive name
      Deliverable 5.2 with a descriptive name
      Deliverable 5.3 with a descriptive name
      Deliverable 5.4 with a descriptive name
      Deliverable 5.5 with a descriptive name
      Deliverable 5.6 with a descriptive name
```

<!-- pagebreak -->

## M31 · Timeline, 25 periods

```mermaid
timeline
    title Long history
    2000 : Event 0a : Event 0b
    2001 : Event 1a : Event 1b
    2002 : Event 2a : Event 2b
    2003 : Event 3a : Event 3b
    2004 : Event 4a : Event 4b
    2005 : Event 5a : Event 5b
    2006 : Event 6a : Event 6b
    2007 : Event 7a : Event 7b
    2008 : Event 8a : Event 8b
    2009 : Event 9a : Event 9b
    2010 : Event 10a : Event 10b
    2011 : Event 11a : Event 11b
    2012 : Event 12a : Event 12b
    2013 : Event 13a : Event 13b
    2014 : Event 14a : Event 14b
    2015 : Event 15a : Event 15b
    2016 : Event 16a : Event 16b
    2017 : Event 17a : Event 17b
    2018 : Event 18a : Event 18b
    2019 : Event 19a : Event 19b
    2020 : Event 20a : Event 20b
    2021 : Event 21a : Event 21b
    2022 : Event 22a : Event 22b
    2023 : Event 23a : Event 23b
    2024 : Event 24a : Event 24b
```

# 7. Containers and neighbours

<!-- pagebreak -->

## M32 · Tall diagram in a list item


1. Step one, with a tall diagram:

   ```mermaid
   flowchart TD
       s1[Step 1] --> s2[Step 2]
       s2[Step 2] --> s3[Step 3]
       s3[Step 3] --> s4[Step 4]
       s4[Step 4] --> s5[Step 5]
       s5[Step 5] --> s6[Step 6]
       s6[Step 6] --> s7[Step 7]
       s7[Step 7] --> s8[Step 8]
       s8[Step 8] --> s9[Step 9]
       s9[Step 9] --> s10[Step 10]
       s10[Step 10] --> s11[Step 11]
       s11[Step 11] --> s12[Step 12]
       s12[Step 12] --> s13[Step 13]
       s13[Step 13] --> s14[Step 14]
       s14[Step 14] --> s15[Step 15]
       s15[Step 15] --> s16[Step 16]
       s16[Step 16] --> s17[Step 17]
       s17[Step 17] --> s18[Step 18]
       s18[Step 18] --> s19[Step 19]
       s19[Step 19] --> s20[Step 20]
       s20[Step 20] --> s21[Step 21]
       s21[Step 21] --> s22[Step 22]
       s22[Step 22] --> s23[Step 23]
       s23[Step 23] --> s24[Step 24]
       s24[Step 24] --> s25[Step 25]
       s25[Step 25] --> s26[Step 26]
       s26[Step 26] --> s27[Step 27]
       s27[Step 27] --> s28[Step 28]
       s28[Step 28] --> s29[Step 29]
       s29[Step 29] --> s30[Step 30]
       s30[Step 30] --> s31[Step 31]
       s31[Step 31] --> s32[Step 32]
       s32[Step 32] --> s33[Step 33]
       s33[Step 33] --> s34[Step 34]
       s34[Step 34] --> s35[Step 35]
   ```

2. Step two.

<!-- pagebreak -->

## M33 · Tall diagram in a blockquote

> Quoted context.
>
> ```mermaid
> flowchart TD
>     s1[Step 1] --> s2[Step 2]
>     s2[Step 2] --> s3[Step 3]
>     s3[Step 3] --> s4[Step 4]
>     s4[Step 4] --> s5[Step 5]
>     s5[Step 5] --> s6[Step 6]
>     s6[Step 6] --> s7[Step 7]
>     s7[Step 7] --> s8[Step 8]
>     s8[Step 8] --> s9[Step 9]
>     s9[Step 9] --> s10[Step 10]
>     s10[Step 10] --> s11[Step 11]
>     s11[Step 11] --> s12[Step 12]
>     s12[Step 12] --> s13[Step 13]
>     s13[Step 13] --> s14[Step 14]
>     s14[Step 14] --> s15[Step 15]
>     s15[Step 15] --> s16[Step 16]
>     s16[Step 16] --> s17[Step 17]
>     s17[Step 17] --> s18[Step 18]
>     s18[Step 18] --> s19[Step 19]
>     s19[Step 19] --> s20[Step 20]
>     s20[Step 20] --> s21[Step 21]
>     s21[Step 21] --> s22[Step 22]
>     s22[Step 22] --> s23[Step 23]
>     s23[Step 23] --> s24[Step 24]
>     s24[Step 24] --> s25[Step 25]
>     s25[Step 25] --> s26[Step 26]
>     s26[Step 26] --> s27[Step 27]
>     s27[Step 27] --> s28[Step 28]
>     s28[Step 28] --> s29[Step 29]
>     s29[Step 29] --> s30[Step 30]
>     s30[Step 30] --> s31[Step 31]
>     s31[Step 31] --> s32[Step 32]
>     s32[Step 32] --> s33[Step 33]
>     s33[Step 33] --> s34[Step 34]
>     s34[Step 34] --> s35[Step 35]
> ```

<!-- pagebreak -->

## M34 · Three medium diagrams back to back, no text between

```mermaid
flowchart TD
    k0x1[Item 1] --> k0x2[Item 2]
    k0x2[Item 2] --> k0x3[Item 3]
    k0x3[Item 3] --> k0x4[Item 4]
    k0x4[Item 4] --> k0x5[Item 5]
    k0x5[Item 5] --> k0x6[Item 6]
    k0x6[Item 6] --> k0x7[Item 7]
    k0x7[Item 7] --> k0x8[Item 8]
    k0x8[Item 8] --> k0x9[Item 9]
    k0x9[Item 9] --> k0x10[Item 10]
    k0x10[Item 10] --> k0x11[Item 11]
    k0x11[Item 11] --> k0x12[Item 12]
```

```mermaid
flowchart TD
    k1x1[Item 1] --> k1x2[Item 2]
    k1x2[Item 2] --> k1x3[Item 3]
    k1x3[Item 3] --> k1x4[Item 4]
    k1x4[Item 4] --> k1x5[Item 5]
    k1x5[Item 5] --> k1x6[Item 6]
    k1x6[Item 6] --> k1x7[Item 7]
    k1x7[Item 7] --> k1x8[Item 8]
    k1x8[Item 8] --> k1x9[Item 9]
    k1x9[Item 9] --> k1x10[Item 10]
    k1x10[Item 10] --> k1x11[Item 11]
    k1x11[Item 11] --> k1x12[Item 12]
```

```mermaid
flowchart TD
    k2x1[Item 1] --> k2x2[Item 2]
    k2x2[Item 2] --> k2x3[Item 3]
    k2x3[Item 3] --> k2x4[Item 4]
    k2x4[Item 4] --> k2x5[Item 5]
    k2x5[Item 5] --> k2x6[Item 6]
    k2x6[Item 6] --> k2x7[Item 7]
    k2x7[Item 7] --> k2x8[Item 8]
    k2x8[Item 8] --> k2x9[Item 9]
    k2x9[Item 9] --> k2x10[Item 10]
    k2x10[Item 10] --> k2x11[Item 11]
    k2x11[Item 11] --> k2x12[Item 12]
```

<!-- pagebreak -->

## M35 · Text, diagram, text, diagram, text (flow around figures)

Filler paragraph 1: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 2: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 3: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 4: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

```mermaid
flowchart TD
    w0x1[Part 1] --> w0x2[Part 2]
    w0x2[Part 2] --> w0x3[Part 3]
    w0x3[Part 3] --> w0x4[Part 4]
    w0x4[Part 4] --> w0x5[Part 5]
    w0x5[Part 5] --> w0x6[Part 6]
    w0x6[Part 6] --> w0x7[Part 7]
    w0x7[Part 7] --> w0x8[Part 8]
    w0x8[Part 8] --> w0x9[Part 9]
    w0x9[Part 9] --> w0x10[Part 10]
    w0x10[Part 10] --> w0x11[Part 11]
    w0x11[Part 11] --> w0x12[Part 12]
    w0x12[Part 12] --> w0x13[Part 13]
    w0x13[Part 13] --> w0x14[Part 14]
```

Filler paragraph 1: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 2: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 3: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 4: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

```mermaid
flowchart TD
    w1x1[Part 1] --> w1x2[Part 2]
    w1x2[Part 2] --> w1x3[Part 3]
    w1x3[Part 3] --> w1x4[Part 4]
    w1x4[Part 4] --> w1x5[Part 5]
    w1x5[Part 5] --> w1x6[Part 6]
    w1x6[Part 6] --> w1x7[Part 7]
    w1x7[Part 7] --> w1x8[Part 8]
    w1x8[Part 8] --> w1x9[Part 9]
    w1x9[Part 9] --> w1x10[Part 10]
    w1x10[Part 10] --> w1x11[Part 11]
    w1x11[Part 11] --> w1x12[Part 12]
    w1x12[Part 12] --> w1x13[Part 13]
    w1x13[Part 13] --> w1x14[Part 14]
```

Filler paragraph 1: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 2: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 3: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 4: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

```mermaid
flowchart TD
    w2x1[Part 1] --> w2x2[Part 2]
    w2x2[Part 2] --> w2x3[Part 3]
    w2x3[Part 3] --> w2x4[Part 4]
    w2x4[Part 4] --> w2x5[Part 5]
    w2x5[Part 5] --> w2x6[Part 6]
    w2x6[Part 6] --> w2x7[Part 7]
    w2x7[Part 7] --> w2x8[Part 8]
    w2x8[Part 8] --> w2x9[Part 9]
    w2x9[Part 9] --> w2x10[Part 10]
    w2x10[Part 10] --> w2x11[Part 11]
    w2x11[Part 11] --> w2x12[Part 12]
    w2x12[Part 12] --> w2x13[Part 13]
    w2x13[Part 13] --> w2x14[Part 14]
```

Filler paragraph 1: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 2: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

Filler paragraph 3: this text only exists to push the next diagram down the page so it starts at a different offset from the top.

# 8. Landscape sections

<!-- pagebreak -->
<!-- sectionbreak: landscape -->

## M36 · Landscape: 20-node left-to-right

```mermaid
flowchart LR
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
```

## M37 · Landscape: tall top-down, 25 nodes

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
    s6[Step 6] --> s7[Step 7]
    s7[Step 7] --> s8[Step 8]
    s8[Step 8] --> s9[Step 9]
    s9[Step 9] --> s10[Step 10]
    s10[Step 10] --> s11[Step 11]
    s11[Step 11] --> s12[Step 12]
    s12[Step 12] --> s13[Step 13]
    s13[Step 13] --> s14[Step 14]
    s14[Step 14] --> s15[Step 15]
    s15[Step 15] --> s16[Step 16]
    s16[Step 16] --> s17[Step 17]
    s17[Step 17] --> s18[Step 18]
    s18[Step 18] --> s19[Step 19]
    s19[Step 19] --> s20[Step 20]
    s20[Step 20] --> s21[Step 21]
    s21[Step 21] --> s22[Step 22]
    s22[Step 22] --> s23[Step 23]
    s23[Step 23] --> s24[Step 24]
    s24[Step 24] --> s25[Step 25]
```

## M38 · Landscape: realistic wide pipeline

```mermaid
flowchart LR
    subgraph Ingest
        a1[Sources] --> a2[Collector] --> a3[Queue]
    end
    subgraph Process
        b1[Validate] --> b2[Enrich] --> b3[Transform] --> b4[Aggregate]
    end
    subgraph Store
        c1[(Raw)] --> c2[(Cleansed)] --> c3[(Curated)]
    end
    subgraph Serve
        d1[API]
        d2[Dashboards]
        d3[Exports]
        d4[Models]
    end
    a3 --> b1
    b4 --> c1
    c3 --> d1
    c3 --> d2
    c3 --> d3
    c3 --> d4
    b1 -->|rejects| e1[Dead letter] -.->|replay| a3
```

<!-- sectionbreak: portrait -->

## M39 · Back to portrait: normal diagram after landscape

```mermaid
flowchart TD
    s1[Step 1] --> s2[Step 2]
    s2[Step 2] --> s3[Step 3]
    s3[Step 3] --> s4[Step 4]
    s4[Step 4] --> s5[Step 5]
    s5[Step 5] --> s6[Step 6]
```
