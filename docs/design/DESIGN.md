# Design study and system

This document studies a reference learning-dashboard design. It derives a design
language and a style guide from that design, and maps its components onto the
forward deployed engineer (FDE) learning environment. Use it as the contract for
the dashboard redesign. The components it describes live in `dashboard/ui/`, and
you can see them all on the style guide page at `/dashboard/styleguide.html`.

The reference is a third-party concept shot for a fictional product. This system
borrows its layout ideas and visual principles, not its name, logo, photos, or
copy.

## Why the current dashboard feels cramped

The current dashboard puts everything for a topic on one scrolling page. Day
pages stack the story, goals, readings, steps, lab status, quiz, solution, notes,
and a progress sidebar in a single column. The overview stacks today's card,
statistics, schedule, three week columns, exam readiness, and the course
checklist.

The reference solves the same problem in three ways:

- **One job per screen.** The home screen answers one question: "What do I
  continue now?" Everything else is one click away in the side rail.
- **Few, large, chunked surfaces.** Three cards, one table, and one promotion
  card. Each surface has a single title and at most one action.
- **Color carries grouping, not decoration.** Each course gets one pastel color,
  and that color follows the course everywhere.

## Layout anatomy

```text
┌──────┬──────────────────────────────────────────────────────────┐
│ rail │  top bar: logo ···················· status chip · user  │
│      │  section header: title ··········· filter chips          │
│ icon │  ┌──────────┐ ┌──────────┐ ┌──────────┐                  │
│ icon │  │  card    │ │  card    │ │  card    │   3-column grid  │
│ icon │  └──────────┘ └──────────┘ └──────────┘                  │
│ icon │  ┌─────────────────────────┐ ┌──────────┐                │
│      │  │  list / table (2 cols)  │ │ feature  │  2 + 1 columns │
│ exit │  └─────────────────────────┘ └──────────┘                │
└──────┴──────────────────────────────────────────────────────────┘
```

- **App frame.** A near-black frame wraps everything. The content sits on an
  off-white canvas with a large corner radius, inset from the frame like a
  screen in a device.
- **Side rail.** A narrow, icon-only rail with eight destinations. The active
  item is a yellow rounded square. Utility items (help and settings) sit lower,
  and exit sits at the bottom.
- **Top bar.** The Zero to hero FDE logo on the left, linking to the overview.
  The mark is `dashboard/ui/logo-mark.svg`, and the wordmark is live text.
  A schedule status chip and the user on the right.
- **Section header.** A large title on the left and a filter chip group on the
  right, on the same baseline.
- **Grid.** Three equal columns for cards. The lower row splits two to one: a
  wide list and a narrow feature card.
- **Spacing.** Generous and regular: about 24 px between cards and 40 px of
  canvas padding.

## Design language

Friendly, confident, and calm.

- **Rounded everywhere.** Large radii on containers, medium radii on controls,
  and full pills on tags. Nothing has a sharp corner.
- **Outlined, flat surfaces.** Cards have a thin ink outline and no drop shadow.
  Depth comes from color blocks, not elevation.
- **Pastel blocks with ink text.** Saturated pastels hold dense, high-contrast
  black text.
- **One hot accent.** Orange is reserved for primary actions, links, and the
  wordmark accent. If something is orange, you can click it.
- **Dark for emphasis.** One dark card per screen marks the single most
  important suggestion.
- **Geometric, rounded type.** A rounded geometric typeface at a few large sizes.
  Labels are regular weight, and titles are medium weight. There's no heavy bold,
  except in the logo's wordmark, which uses weight 850 to match the logo.

## Style guide

### Color tokens

| Token | Value | Use |
|---|---|---|
| `--ink` | `#161616` | Text, outlines, active chip fill |
| `--ink-muted` | `#5C5C5C` | Secondary text, table headers |
| `--frame` | `#2B2B2B` | App frame, rail, feature card |
| `--canvas` | `#F6F5F2` | Main background |
| `--surface` | `#FFFFFF` | Tables, inputs, outlined cards |
| `--accent` | `#FF5A2E` | Wordmark accent, decoration, focus ring |
| `--accent-strong` | `#D63F12` | Primary button fill (white text, 4.6:1) |
| `--accent-text` | `#C2410C` | Orange text links on light surfaces (5.2:1) |
| `--yellow` / `--yellow-deep` | `#FFD96A` / `#E8BC3A` | Week 1 card and track; active rail item |
| `--purple` / `--purple-deep` | `#DCC3FA` / `#B28AEA` | Week 2 card and track |
| `--blue` / `--blue-deep` | `#BEE6FA` / `#7EC8DC` | Week 3 card and track |
| `--success`, `--warning`, `--danger` | Green, amber, red | Status text, always with a label |

The contrast ratios come from the WCAG formula:

- Ink on every pastel is at least 11:1.
- Muted text on the canvas is 6.1:1.
- The reference's bright orange with white text is only 3.1:1, which fails
  WCAG AA. Button fills use `--accent-strong` instead, which reaches 4.6:1.

### Typography

The system uses the platform's rounded system font when it has one, and falls
back to the system sans-serif. It loads no web font, so the dashboard stays
offline and private.

| Role | Size and weight | Example |
|---|---|---|
| Display | 34 px, 500 | "My weeks" |
| Card title | 24 px, 500, 1.2 line height | "Foundations" |
| Section title | 22 px, 500 | "Up next" |
| Body | 16 px, 400 | Row titles, labels |
| Small | 14 px, 400 | Row subtitles, table headers |
| Micro | 12 px, 500 | Counters in dot stacks |

### Shape, border, and space

| Token | Value |
|---|---|
| `--r-canvas` | 40 px |
| `--r-card` | 28 px |
| `--r-control` | 14 px |
| `--r-pill` | 999 px |
| `--border` | 1.5 px solid `--ink` |
| Spacing scale | 4, 8, 12, 16, 24, 32, 40 px |

Focus is always visible: a 3 px `--accent` ring with a 2 px offset.

## Component inventory

Each reference component, what it becomes in this environment, and its builder
function in `dashboard/ui/components.js`.

| Reference | FDE version | Builder |
|---|---|---|
| Icon rail with active square | Main navigation: Overview, Curriculum, Scenarios, Mock exam, References, Progress, plus Help and Settings | `rail()` |
| Welcome wordmark | Zero to hero FDE logo: an open book whose right page is a door, with a path leading out | `topBar()` |
| Bell with dot | Status chip, such as "On track" or "2 days behind", that opens the alerts list | `statusChip()` |
| User chip | Your display name and current day, stored locally | `userChip()` |
| Title with filter chips | "My weeks" with All, Week 1, Week 2, and Week 3 | `sectionHeader()`, `chipGroup()` |
| Course card | Week card: theme tag, title, day progress, Continue | `weekCard()` |
| Category tag | Week theme, exam domain, or day type | `tag()` |
| Bookmark | Star a day or reading to revisit | `bookmark()` |
| Progress bar with label | Days done, lab tests passing, quiz score | `progressBar()` |
| Avatar stack with counter | Day-status dots: one circle per day, labeled | `dotStack()` |
| "My next lessons" table | "Up next": day, week, type, hours | `lessonTable()` |
| Dark promotion card | Next milestone: scenario drill, mock exam, or weakest domain | `featureCard()` |
| Primary button | Continue, Start lab, Reveal solution | `button()` |

Components the reference doesn't show, needed to split the cramped pages:

| Component | Purpose | Builder |
|---|---|---|
| Tabs | Split a day into Brief, Learn, Lab, Quiz, Solution, and Notes | `tabs()` |
| Stat tile | One number with a label, for the Progress page | `statTile()` |
| Checklist row | A reading or step you can tick, with minutes | `checkRow()` |
| Empty state | What to do when nothing is there yet | `emptyState()` |

Status never relies on color alone. Every dot, tag, and bar carries a text label
or an accessible name.

## Information architecture

Split each overloaded page so that each screen answers one question.

| Route | Question it answers | Content |
|---|---|---|
| `#/` Overview | What do I do now? | Three week cards, Up next table, Next milestone card |
| `#/week/N` | What's in this week? | Week header card, seven day rows, week outcomes |
| `#/day/<id>/brief` | What's the job? | Story, customer, goals, deliverable |
| `#/day/<id>/learn` | What do I read? | Reading checklist with minutes and reasons |
| `#/day/<id>/lab` | What do I build? | Steps checklist, lab command, live test status |
| `#/day/<id>/quiz` | Did I get it? | Questions with explanations, two columns on wide screens |
| `#/day/<id>/solution` | How would an expert do it? | Walkthrough, pitfalls, FDE takeaway (locked until you try) |
| `#/day/<id>/notes` | What did I learn? | Notes and a journal line |
| `#/scenarios` | Can I handle a customer? | Scenario cards, then one scenario per screen |
| `#/exam` | Am I ready? | Readiness by domain, then the timed exam on its own screen |
| `#/progress` | How am I doing? | Stat tiles, lab table, activity chart, and your journal with a form to add entries |
| `#/review` | What did I get wrong? | Quiz and mock exam questions whose latest answer is wrong, grouped by exam domain, with a retry and the explanation |
| `#/settings` | How do I set things up? | Display name, start date, export, import, reset |
| `#/help` | How does this work? | Program rules, daily routine, Academy path |

## Wide screens

Most study happens on wide screens, so the layout adds columns instead of
stretching content. The page stops growing at 1,920 px, and running text keeps a
line length of about 75 characters.

| Width | Overview | Day page | Scenario page |
|---|---|---|---|
| Up to 760 px | One column, rail at the bottom | One column | One column |
| 761 to 1,100 px | Two columns | One column | One column |
| 1,101 to 1,679 px | Three week cards; Up next and milestone; readiness and Academy path | Tab content, then a sticky summary from 1,281 px | Brief and answer side by side |
| 1,680 px and wider | Week cards and milestone in one row; Up next, readiness, and Academy path in the next | Wider summary; readings, quiz, and lab in two columns from 1,500 px | Brief, answer, and rubric in three columns |

## Features to build

1. **App shell.** Frame, rail, top bar, and canvas, with keyboard and
   screen-reader support. On narrow screens, the rail moves to the bottom.
2. **Week-colored theming.** Week 1 yellow, week 2 purple, and week 3 blue,
   carried from the overview card into every day of that week.
3. **Continue logic.** Every Continue button opens the first unfinished tab of
   the first unfinished day.
4. **Day tabs.** Day pages split into six tabs, with a completion mark on each
   tab.
5. **Up next.** The table lists the next five unfinished days with type and
   hours.
6. **Next milestone card.** It picks the most useful next step: the scenario
   drill this week, the mock exam, or the weakest exam domain.
7. **Day locks.** Day N opens when day N-1 is complete: its lab tests pass, if
   it has a lab, and every quiz question is answered. A locked day shows only its
   title and Brief tab, with a lock and the reason. A week's scenarios open with
   its review day, and the mock exam opens after day 7.
8. **Alerts.** The status chip lists days behind schedule, labs in progress, and
   the days with a session today. Before your start date, on days off, and
   between sessions, it shows your next session instead. Before you start, the
   chip reads "Starts" and the date.
9. **Bookmarks.** You can star days and readings, and filter by bookmarks.
10. **Review my mistakes.** Opened from Progress and the mock exam result. It
    lists every day quiz and mock exam question whose latest answer is wrong,
    grouped by exam domain. A day quiz question counts toward the domain of the
    day's first exam task. You can retry each question in place; a correct
    answer takes it off the list, and a wrong one opens the explanation.
11. **Journal.** The Progress page lists `progress/journal.md` by date, newest
    first, with each day's notes under its newest date. A form adds an entry
    through `POST /api/journal`, which writes the same file as `fde.py log`.
12. **Suggested time.** The Brief tab splits the day's hours: readings take
    their listed minutes, the quiz about 2 minutes a question, notes 10 minutes,
    and the lab, or review practice on review days, the rest. When a day spans
    more than one study session, it shows what to do in each, with dates.
13. **Update notice.** `GET /api/status` returns a fingerprint of the
    dashboard and curriculum files. When it changes under an open page, for
    example after `git pull`, a bar asks you to reload. It never reloads on its
    own, so nothing you're typing is lost.
14. **Settings.** Display name, start date, theme, export and import, and reset.

## Skills the work needs

These are the skills needed to build the redesign, and the parts of this
repository where each one applies.

| Skill | Where it applies |
|---|---|
| Visual design systems: tokens, scales, and component APIs | `dashboard/ui/tokens.css`, this document |
| Semantic HTML and accessibility (WCAG 2.2 AA): landmarks, focus, contrast, tabs pattern | Rail, tabs, tables, status labels |
| CSS layout: grid, container sizing, responsive breakpoints | App shell, card grid, 2 + 1 row |
| Vanilla JavaScript UI composition: render functions, hash routing, local state | `dashboard/ui/components.js`, `dashboard/app.js` |
| Information architecture and content design | Route table above, tab split, microcopy |
| Visual regression checking in a real browser | Style guide page, before-and-after screenshots |
