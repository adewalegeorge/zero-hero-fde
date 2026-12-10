# Curriculum data schema

The dashboard reads `curriculum/program.json` and `curriculum/week1.json`,
`week2.json`, and `week3.json`. Each week file must be valid JSON with this
shape. Write all text in plain sentences; the dashboard renders `**bold**` and
`` `code` `` inside strings, and nothing else.

```jsonc
{
  "week": 1,
  "title": "Foundations: single calls, done well",
  "theme": "One paragraph: what this week builds and why it comes first.",
  "academy_courses": ["claude-platform-101"],      // slugs from program.json academy.courses
  "exam_domains": [4, 5],                            // domain numbers from program.json exam.domains
  "outcomes": ["What you can do at the end of the week", "..."],
  "days": [
    {
      "id": "w1d1",                                  // w<week>d<day>, day 1-7
      "day_number": 1,                               // 1-21 across the program
      "title": "API fundamentals",
      "type": "lab",                                 // "lab" | "scenario" | "review" | "capstone"
      "hours": 6,
      "exam_tasks": ["1.1", "5.1"],                  // task statement numbers
      "story": {
        "customer": "Harbor Mutual Insurance (fictional)",
        "situation": "What is happening at the customer, 2-4 sentences.",
        "ask": "The concrete thing the customer needs from you today."
      },
      "goals": ["By the end of the day you can ...", "..."],
      "learn": [                                     // references, in the order to study them
        {"title": "Claude with the Anthropic API (Academy course)",
         "url": "https://academy.claude.com/courses/building-with-the-claude-api",
         "source": "Anthropic Academy",               // Anthropic Academy | Claude Docs | Anthropic Engineering | Anthropic Courses (GitHub) | Claude Cookbooks | Claude Code Docs | MCP | Exam guide
         "minutes": 60,
         "why": "One sentence: what to take from it."}
      ],
      "steps": ["Numbered task, imperative voice", "..."],
      "lab": {                                       // omit for review days
        "id": "w1d1",
        "path": "labs/w1d1_api_fundamentals",
        "command": "python3 fde.py test w1d1",
        "summary": "One sentence on what you build."
      },
      "solution": {
        "summary": "2-3 sentences: the approach.",
        "walkthrough": ["Step-by-step explanation of the reference solution", "..."],
        "pitfalls": ["Common mistake and why it hurts", "..."],
        "fde_takeaway": "One sentence on how this shows up in real customer work."
      },
      "quiz": [                                      // 4-6 per lab day; 10+ on review days
        {"q": "Question text",
         "options": ["A", "B", "C", "D"],
         "answer": 1,                                // index into options
         "why": "Explanation of the right answer and why the others are wrong."}
      ],
      "deliverable": "What you produce and could show a customer or interviewer."
    }
  ],
  "scenarios": [                                     // 2 per week: realistic customer simulations
    {
      "id": "s1-1",
      "title": "Claims intake extraction for Harbor Mutual",
      "customer": "Harbor Mutual Insurance (fictional)",
      "difficulty": "core",                          // core | stretch
      "brief": "The situation as the customer would describe it.",
      "constraints": ["Hard constraints: data, latency, budget, compliance"],
      "your_task": ["What you must produce"],
      "rubric": [{"criterion": "What a strong answer does", "points": 3}],
      "model_answer": ["How a senior FDE would approach it, step by step"],
      "red_flags": ["Answers that should lose points"]
    }
  ],
  "exam_questions": [                                // 10-12 per week, scenario-based, multiple choice
    {"domain": 4, "task": "4.3", "scenario": "Structured Data Extraction",
     "q": "...", "options": ["...", "...", "...", "..."], "answer": 0, "why": "..."}
  ]
}
```

## Rules

- Use only reference URLs from `docs/REFERENCES.md`. Don't invent URLs.
- Every customer is fictional. Mark it with "(fictional)" the first time.
- Write the exam questions yourself. Don't copy questions from the official guide.
- Follow the Google developer documentation style: second person, present tense,
  active voice, sentence-case headings, no "simply", "just", "easy", or "please".
