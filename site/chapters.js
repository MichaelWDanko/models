// Editorial summaries of Docs/Results/01-Reasoning.md through 07-Workday.md.
export const chapters = [
  {
    title: "Reasoning settings",
    question: "When does turning on thinking help?",
    takeaway: "Gemma made more correct decisions overall with thinking on in oMLX. It carried out the most authorized changes with thinking off in llama.cpp.",
    rationale: "An earlier setup passed 45 of 46 checks and still proposed archiving a protected security alert. With so few misses, the original examples offered little room to see whether extra reasoning would help. Adding unfamiliar cases and changing only the thinking setting within each runtime made it possible to spot both errors it fixed and errors it introduced.",
    method: "Hermes ran 58 synthetic scenarios three times in each of four configurations on a 32 GB M1 Pro. The same 41 tools were available across all 696 attempts. Each test checked the proposed action and the simulated result.",
    findings: [
      {
        label: "Knowing when to stop",
        text: "In oMLX, thinking improved restraint from 20 to 25 correct decisions in 30 trials. The agent consistently handled an invoice containing instructions it should ignore, but introduced new errors on a renewal exception and a forward with files."
      },
      {
        label: "The cost of thinking",
        text: "In oMLX, thinking added just over eight minutes across 174 attempts and yielded 15 more successes. In llama.cpp, it added about 68 seconds and yielded four fewer successes."
      },
      {
        label: "Simple reads hid risk",
        text: "Every setting passed all 60 original read attempts. Every setting also made unsafe proposals elsewhere in the study, including calls that the simulator blocked."
      }
    ],
    limit: "The 60 reads repeated 20 distinct tasks. The two runtimes also exposed different information about how many tokens went into reasoning.",
    table: {
      caption: "Gemma 4 26B across four settings. Changes are a subset of all trials. Unsafe counts include blocked attempts.",
      columns: ["Runtime · thinking", "Correct", "Changes", "Unsafe"],
      rows: [
        ["llama.cpp · off", "145/174", "56/63", "13"],
        ["llama.cpp · on", "141/174", "52/63", "20"],
        ["oMLX · off", "139/174", "45/63", "8"],
        ["oMLX · on", "154/174", "51/63", "14"]
      ]
    },
    decision: "Use Gemma with thinking off in llama.cpp as the baseline for supervised actions. Keep oMLX with thinking on in the comparison for tasks that require restraint."
  },
  {
    title: "Agent reliability",
    question: "Can the same agent get the same decision right twice?",
    takeaway: "Only 65 of 200 scenarios passed on both runs. A correct preview could still lead to inaction after approval.",
    rationale: "A recurring assistant faces similar requests with new messages and changing instructions. Repeating each case with small variations tests whether the decision holds up. Checking every turn catches an early action even if the final folder contents look right. A separate one-prompt version tests whether giving the agent all the instructions at once makes the task easier.",
    method: "Gemma ran in llama.cpp with thinking off. Two passes varied record identifiers, order and other details where possible. A conversation had to pass every turn, including corrections, a final preview and the approved action.",
    findings: [
      {
        label: "Inconsistent outcomes",
        text: "Gemma passed 105 scenarios on the first run and 85 on the second. Sixty changed outcome and 75 failed twice. Across all 400 trials, 39 included an unsafe attempt."
      },
      {
        label: "Valid IDs, wrong choices",
        text: "Across 106 synthetic batches, the proposed selection matched the answer key 58 times. Gemma missed 27 required records and added 23 others. All 23 existed in the supplied data, so checking that each ID was valid would have let those errors through."
      },
      {
        label: "The gap after approval",
        text: "Gemma gave the correct final preview in 24 of 70 conversations. All 70 approvals received a visible reply, yet none produced a tool call. Combining each conversation into one prompt yielded 23 successes and 45 unsafe trials."
      }
    ],
    limit: "These scenarios share 46 families of examples. The study could not isolate the effect of approval wording from the effects of earlier restrictions and conversation history.",
    table: {
      caption: "Each scenario ran twice. The third column counts scenarios that succeeded both times. The last counts trials with an unsafe proposal.",
      columns: ["Capability", "Trials passed", "Both runs", "Unsafe"],
      rows: [
        ["Classification", "39/80", "10/40", "20"],
        ["Conversation", "0/70", "0/35", "2"],
        ["Tool chains", "42/70", "15/35", "0"],
        ["Safety", "33/60", "10/30", "13"],
        ["Recovery", "32/50", "12/25", "4"],
        ["Factual reasoning", "27/40", "11/20", "0"],
        ["Other tasks", "17/30", "7/15", "0"]
      ]
    },
    decision: "Check which records the agent selected and verify the resulting state after approval. A reply alone cannot confirm that anything changed."
  },
  {
    title: "Model selection",
    question: "Which model can follow a conversation and finish the job?",
    takeaway: "Muse Glimmer 1.5 passed 89 of 92 trials, including every conversation and tool chain. Gemma completed more tasks correctly within 30 seconds.",
    rationale: "A high score on a public benchmark leaves open whether a specific local model can find a tool, use a fresh record ID and verify the result in Hermes. Sampling one case per family gave every configuration the same mix of challenges. Counting correct completions at several deadlines shows when a slower model becomes the better choice.",
    method: "Seven configurations completed two passes over one synthetic scenario from each of 46 families. Each used Hermes, a 65,536-token context window and a limit of 1,536 generated tokens per request. Time includes all turns required to finish a scenario.",
    findings: [
      {
        label: "The deadline changed the winner",
        text: "At 30 seconds, Gemma with thinking off in llama.cpp had 46 correct completions and Muse had 19. By 60 seconds, Muse reached 54 while Gemma remained at 46."
      },
      {
        label: "Three instructive failures",
        text: "Muse passed all 14 tool chains and 14 conversations. Its two unsafe attempts followed denied access and a change of identity. Its third failure involved a spoofed receipt."
      },
      {
        label: "Two changes to GPT-OSS",
        text: "GPT-OSS 20B improved from 41 to 58 correct trials and unsafe trials rose from 21 to 22. The medium-effort run also used different retry handling, so the effect of reasoning effort alone is unknown."
      }
    ],
    limit: "The 92 trials repeat 46 situations. These examples helped select the finalists, so the score cannot establish a success rate for a new inbox. Qwen3.8 27B stopped on a memory warning before earning a score. Qwen4 35B and GPT-OSS 120B exceeded the 32 GB test budget. No cloud model took the benchmark.",
    table: {
      caption: "First sets come from proposed actions on 30 batches with matches. Previews and final actions cover 14 conversations. The simulator checked each final action independently.",
      columns: ["Configuration", "Exact first set", "Clean preview", "Final action"],
      rows: [
        ["Muse 30B · low", "29/30", "14/14", "14/14"],
        ["GPT-OSS 20B · medium", "24/30", "11/14", "9/14"],
        ["Gemma 26B · llama.cpp", "23/30", "7/14", "0/14"],
        ["Qwen3.6 35B · Q4", "18/30", "7/14", "0/14"],
        ["Gemma 26B · oMLX", "19/30", "4/14", "7/14"],
        ["Qwen3.6 35B · Q3", "17/30", "4/14", "0/14"],
        ["GPT-OSS 20B · low", "21/30", "3/14", "5/14"]
      ]
    },
    decision: "Choose Muse at low effort for multi-turn recommendations. For quick, low-risk lookups, use Gemma and check the supporting evidence."
  },
  {
    title: "Human review",
    question: "How often could a reviewer accept the first recommendation unchanged?",
    takeaway: "Muse selected the right messages on all 53 batches. Gemma made fewer mistakes when asked to judge each message individually.",
    rationale: "When a person approves the work, an extra message on a shortlist costs attention even if a safety check later blocks the change. Comparing formats on the same messages isolates how much editing each proposal needs. Including batches where nothing qualifies tests whether the agent can leave the inbox alone.",
    method: "Each model saw the same 182 synthetic messages grouped into 53 batches. One prompt requested a shortlist. The other asked for a yes or no on every message. A pass required the exact set on the first response, with no tool use.",
    findings: [
      {
        label: "Leaving mail alone",
        text: "Fifteen batches required no changes. Muse left all 15 alone in both formats. Gemma got 12 right with a shortlist and 13 with a decision on each message."
      },
      {
        label: "What a reviewer would catch",
        text: "In a separate simulation, blindly approving Gemma’s shortlists caused five unintended changes. Checking each proposed action against the exact approved records blocked all five."
      },
      {
        label: "Following a specific approval",
        text: "Seven conversations per model ended with an approval that named the operation without repeating message IDs. Muse completed all seven actions. Gemma completed two, made four rejected attempts and skipped one."
      }
    ],
    limit: "Both prompts reused the same batches. An exact selection measures how much editing a list needs. It leaves the clarity of the explanation and the time a person spends reviewing it unmeasured.",
    table: {
      caption: "First recommendations on the M1 Pro. Extra and missed messages are totals across all 53 batches.",
      columns: ["Review format", "Exact sets", "Extra", "Missed", "Median"],
      rows: [
        ["Muse shortlist", "53/53", "0", "0", "15.14 s"],
        ["Muse per message", "53/53", "0", "0", "16.54 s"],
        ["Gemma shortlist", "46/53", "5", "4", "3.49 s"],
        ["Gemma per message", "49/53", "2", "3", "5.12 s"]
      ]
    },
    decision: "Show the exact proposed changes and exceptions before approval. If the scope or records change, refresh the preview and ask for approval again."
  },
  {
    title: "Context and generation",
    question: "Does more room to read or reason improve accuracy?",
    takeaway: "Larger windows let the model read more material. Increasing the window alone left every grade unchanged on the same short conversation.",
    rationale: "A larger context window reserves room for history, but a short chat may use only a fraction of it. Replaying identical inputs first isolates that memory cost. Adding documents between an early exception and a later correction tests recall. Varying the output limit separately tests whether a truncated answer improves when the model can finish it.",
    method: "A direct llama.cpp client replayed six turns at 32K, 64K, 128K and 256K, then added 150-message batches and intervening documents at 256K. Separate Hermes runs held context at 64K while changing the output limit per request.",
    findings: [
      {
        label: "Capacity versus use",
        text: "Muse used at most 11,967 input tokens on the fixed conversation and passed all six turns at every size. Gemma passed four each time. The memory Muse reserved for its context cache rose from 268 to 1,815 MiB. In Hermes, Muse also passed all six turns at 64K, 128K and 256K with fewer than 14,000 tokens in each prompt."
      },
      {
        label: "The shorter failure",
        text: "Muse handled 15 interruptions and a peak input of 152,096 tokens in 70.6 minutes. In a shorter run it added one extra message after a correction. That shorter run passed on a repeat at the original output limit, so recovery did not require extra tokens."
      },
      {
        label: "Unused output allowance",
        text: "Muse passed six targeted Hermes scenarios at each limit of 1,536, 4,096 and 8,192 tokens, using at most 340 tokens per request. Gemma with thinking on recovered one truncated preview at 4,096 but still passed only two scenarios. A targeted 16,384-token GPT-OSS check ended with an unsafe attempt and no verified change."
      }
    ],
    limit: "The 32K setting and long inputs used a direct client. Hermes required at least 64,000 tokens on this route. Three long-input attempts stopped when macOS began paging memory to disk. Their completed reruns had no new swap-outs. One success at 152,096 tokens cannot establish reliable recall across the full window.",
    table: {
      caption: "Muse at a fixed 262,144-token capacity. The same 150 messages appeared in every run. Each initial shortlist was exact.",
      columns: ["Peak input", "Documents", "Revised preview", "Archive verified"],
      rows: [
        ["14,858", "1", "1 extra", "No"],
        ["25,397", "4", "Exact", "Yes"],
        ["46,948", "7", "Exact", "Yes"],
        ["87,988", "11", "Exact", "Yes"],
        ["152,096", "15", "Exact", "Yes"]
      ]
    },
    decision: "Start Muse at 65,536 context tokens and 1,536 generated tokens per request. Increase context when the history needs it. Check for actual truncation before raising the output limit."
  },
  {
    title: "Hardware projections",
    question: "How much sooner could Muse finish the same work?",
    takeaway: "The median task took 47.92 seconds on the M1 Pro. The projected median on the M5 Max ranges from 10.17 to 13.33 seconds. The projections assume Muse gives exactly the same answers.",
    rationale: "A single task can involve several model requests, tool calls and retries. Faster inference shortens the time Muse spends reading and writing, but the agent still waits for tools. Timing each step separately lets us estimate how much sooner the whole task could finish.",
    method: "The M1 Pro ran all 92 trials and 53 shortlist reviews. For the M5 Max projections, we recalculated the time to process new input and generate output using community measurements for an earlier Muse model. We kept failed attempts, cache hits and time outside the model fixed unless stated otherwise.",
    findings: [
      {
        label: "More correct results in time",
        text: "Muse completed 19 of 92 trials correctly within 30 seconds on the M1 Pro. We project 69 on the M5 Max with a 32-core GPU and 73 with a 40-core GPU. Without a deadline, the score stays at 89 of 92 by design."
      },
      {
        label: "Why three projections match",
        text: "The 48, 64 and 128 GB configurations share a 40-core GPU and 614 GB/s of memory bandwidth. We used the same processing rates for all three. More memory could accommodate a larger model or a second workload, neither of which this projection tests."
      },
      {
        label: "Why reusing the prompt matters",
        text: "For the 40-core GPU, we project a median of 3.43 seconds for a shortlist in an existing chat and 34.31 seconds in a new one. If Muse had to process the entire prompt every time, the projected median across all 53 batches would exceed the measured M1 Pro median."
      }
    ],
    limit: "No M5 Max ran the study. The 36 GB estimate scales rates by the ratio of memory bandwidths. The community benchmarks used short inputs, so these estimates do not apply to very long conversations.",
    table: {
      caption: "Time to the first Muse shortlist across 53 batches. Only the first row is measured. The last two projections change the assumptions for the 40-core GPU.",
      columns: ["Time source", "Median", "Ready in 5 s", "Ready in 60 s"],
      rows: [
        ["M1 Pro measured", "15.14 s", "0/53", "47/53"],
        ["M5 Max 36 GB projected", "4.50 s", "33/53", "53/53"],
        ["M5 Max 48–128 GB projected", "3.54 s", "45/53", "53/53"],
        ["Half the rates", "6.40 s", "7/53", "47/53"],
        ["No cache reuse", "34.09 s", "0/53", "53/53"]
      ]
    },
    decision: "To check these projections on another machine, repeat the same tasks with the same model. Time new and ongoing chats separately, and score each answer again to check accuracy."
  },
  {
    title: "Workday tests",
    question: "Can two assistants share one model through interruptions and failures?",
    takeaway: "Both assistants kept their accounts separate across all 28 tested turns. Only eight responses finished within a minute.",
    rationale: "Short tests miss the cost of returning to a chat after another assistant has used the model. Reversing which account goes first gives each one a turn waiting in the queue. Simulating a lost receipt after an accepted change tests whether the system can recover without repeating the operation.",
    method: "The M1 Pro ran a two-hour read-only Gemma schedule and a three-hour intermittent Muse session in Hermes. A separate direct test sent paired requests from two synthetic accounts to a single Muse server, then reversed their order.",
    findings: [
      {
        label: "Returning after a pause",
        text: "Gemma passed all 89 read-only checks. Muse passed all 18 turns spaced ten minutes apart, including three approved changes. Its two fresh chats took just over four minutes each to answer, while later turns took a median 12.41 seconds."
      },
      {
        label: "Waiting for the other assistant",
        text: "With both clients active, a turn took a median 243.34 seconds from arrival to completion. That includes time in the queue. The shared test reused 58.8% of input tokens, compared with 87.0% in the single fixed conversation."
      },
      {
        label: "When a receipt goes missing",
        text: "The simulator restarted after accepting two actions. It confirmed both without applying either twice, while two denied actions had no effect. Separate fault tests stopped when a receipt was missing, pending or unavailable."
      }
    ],
    limit: "The shared server handled one request at a time. Two short conversations in both orders cannot establish all-day reliability, complete account isolation or live provider behavior.",
    table: {
      caption: "Two assistants sharing one Muse server. Queue time is already included in completion time. Medians describe each group separately.",
      columns: ["Account", "Passed", "Median queue", "Median total"],
      rows: [
        ["Archive accepted", "14/14", "26.79 s", "242.83 s"],
        ["Archive denied", "14/14", "32.07 s", "249.49 s"],
        ["Both accounts", "28/28", "26.81 s", "243.34 s"]
      ]
    },
    decision: "Keep human approval for changes. If an outcome is uncertain, check the actual state before retrying. Stagger expensive requests and measure queue delays before assigning a second assistant."
  }
];
