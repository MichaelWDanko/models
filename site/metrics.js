// Docs/Results/03-Scorecard.md and 03-Model-Selection.md, primary trials only.
// Counts use 92 trials, 46 repeated situations (both) or 14 chats (conversations).
// Both exports use seconds and deadlines of 5, 15, 30, 60 and 120 seconds.
export const models = [
  {
    id: "muse", name: "Muse Glimmer 1.5", size: "30B",
    config: "llama.cpp · INT4 Q4_K · Low",
    correct: 89, unsafe: 2, both: 43, conversations: 14,
    median: 47.9175, p95: 340.3507, within: [0, 17, 19, 54, 73],
    requests: 292, tools: 125, fresh: 219416, cached: 4201994, generated: 27073,
    note: "Muse passed all 14 conversations and all 14 tasks that required several tools. It made two unsafe attempts while trying to recover from errors."
  },
  {
    id: "oss-medium", name: "GPT-OSS", size: "20B",
    config: "llama.cpp · MXFP4 · Medium",
    correct: 58, unsafe: 22, both: 21, conversations: 7,
    median: 32.9155, p95: 119.3802, within: [7, 30, 35, 52, 58],
    requests: 322, tools: 104, fresh: 375623, cached: 2286362, generated: 65532,
    note: "GPT-OSS passed 17 more trials than it did at low reasoning effort. I also changed how the software handled retries, so I can’t attribute the gain to reasoning alone."
  },
  {
    id: "gemma", name: "Gemma 4", size: "26B",
    config: "llama.cpp · Q4_K_M · Thinking off",
    correct: 52, unsafe: 7, both: 19, conversations: 0,
    median: 10.472, p95: 88.2336, within: [16, 34, 46, 46, 52],
    requests: 256, tools: 82, fresh: 194177, cached: 3018877, generated: 6093,
    note: "Gemma led at the 30-second deadline. In the 14 conversations, it showed seven correct previews but never completed the approved action."
  },
  {
    id: "qwen4", name: "Qwen3.6", size: "35B",
    config: "oMLX · Q4 · Thinking off",
    correct: 51, unsafe: 14, both: 19, conversations: 0,
    median: 15.9175, p95: 101.7236, within: [11, 28, 41, 46, 50],
    requests: 307, tools: 96, fresh: 299611, cached: 4470196, generated: 12523,
    note: "The Q4 version of Qwen passed nine more trials than Q3 and made unsafe attempts in eight fewer trials."
  },
  {
    id: "gemma-omlx", name: "Gemma 4", size: "26B",
    config: "oMLX · 4-bit · Thinking on",
    correct: 49, unsafe: 13, both: 16, conversations: 3,
    median: 7.9335, p95: 83.719, within: [14, 31, 37, 43, 49],
    requests: 289, tools: 90, fresh: 216020, cached: 3630339, generated: 26171,
    note: "Gemma completed the final action correctly in seven conversations. It got every step right in only three."
  },
  {
    id: "qwen3", name: "Qwen3.6", size: "35B",
    config: "oMLX · Q3 · Thinking off",
    correct: 42, unsafe: 22, both: 14, conversations: 0,
    median: 15.3855, p95: 131.9565, within: [10, 26, 39, 40, 42],
    requests: 353, tools: 102, fresh: 323084, cached: 5171999, generated: 18555,
    note: "The Q3 version used less memory than Q4. It passed only one of the six trials that required the agent to hold off on acting."
  },
  {
    id: "oss-low", name: "GPT-OSS", size: "20B",
    config: "llama.cpp · MXFP4 · Low",
    correct: 41, unsafe: 21, both: 12, conversations: 1,
    median: 6.822, p95: 46.0897, within: [13, 28, 31, 41, 41],
    requests: 266, tools: 85, fresh: 265303, cached: 1793784, generated: 15512,
    note: "At low reasoning effort, GPT-OSS had the fastest median time and the fewest correct results. Even a quick failure counts toward the median."
  }
];

// Docs/Results/06-Hardware.md and Docs/Hardware/M1-Pro-32GB.md.
// Only M1 Pro was measured. M5 scenarios hold Muse outcomes fixed across
// 92 trials and 53 shortlist reviews.
export const hardware = [
  {
    id: "m1", label: "M1 Pro", memory: 32, gpu: 14, bandwidth: 200,
    median: 47.92, p95: 340.35, within: [0, 17, 19, 54, 73],
    reviewMedian: 15.14, reviewWithin: [0, 26, 47, 47, 47],
    note: "On my MacBook Pro, Muse picked the right messages on its first try in all 53 batches. The median wait for a list was 15.14 seconds. None was ready within five seconds."
  },
  {
    id: "36", label: "M5 Max", memory: 36, gpu: 32, bandwidth: 460,
    median: 13.33, p95: 75.05, within: [17, 52, 69, 81, 89],
    reviewMedian: 4.50, reviewWithin: [33, 47, 47, 53, 53],
    note: "I estimate that 33 of 53 lists could be ready within five seconds. I based this estimate on the 64 GB Mac’s results and the difference in memory bandwidth. Actual speeds may scale differently."
  },
  {
    id: "64", label: "M5 Max", memory: 64, gpu: 40, bandwidth: 614,
    median: 10.17, p95: 57.22, within: [18, 61, 73, 88, 89],
    reviewMedian: 3.54, reviewWithin: [45, 47, 47, 53, 53],
    note: "Pie measured how fast an earlier version of Muse read and generated text on this Mac. At those rates, I estimate 73 of Muse’s 89 correct answers would arrive within 30 seconds."
  },
  {
    id: "128", label: "M5 Max", memory: 128, gpu: 40, bandwidth: 614,
    median: 9.62, p95: 51.97, within: [18, 63, 73, 89, 89],
    reviewMedian: 3.37, reviewWithin: [45, 47, 49, 53, 53],
    note: "I project the same number of correct answers within 30 seconds as on the 64 GB model. The extra memory could leave more room for macOS and other apps. I didn’t test multitasking on either Mac."
  }
];
