# doc-natural-check — Quick Start Guide

This guide is for first-time users. You do not need to understand the source code. Choose the method that matches your setup.

## What the tool does

doc-natural-check starts with a **read-only audit**, then repairs selected issues only after your approval, and finally re-audits the result. Repairs always create a separate copy and never overwrite the source.

- Supported formats: `.docx`, `.xlsx`, `.pptx`, `.txt`, and `.md`.
- The audit phase never modifies the source; the repair phase writes only to a separate copy.
- The tool cannot prove that a document was written by AI or by a human.
- Style signals can produce false positives. Do not rewrite natural text merely to reduce the number of findings.
- It does not falsify authorship, timestamps, or revision history, and it does not guarantee that a document will pass an AI detector.

## Option 1: Use an AI agent

If your AI agent supports skill installation, file access, and command execution, send it this request:

```text
Please check your platform's skill-installation process and permissions first.
If supported, install https://github.com/daoba5201314-star/doc-natural-check
and read its SKILL.md. Explain how I can upload a supported document and run
a read-only audit. Do not claim that installation or auditing succeeded unless
you actually performed the operation.
```

After setup, upload a document and specify the context. Examples:

- “Please audit this thesis in academic mode.”
- “Please check this Word report in report mode.”
- “First audit the document and show me a repair plan. Make changes only after I approve; preserve the original and save a separate copy.”

Platform capabilities vary. Reading a skill does not automatically grant an agent access to files or permission to run Python. If the agent cannot execute the audit, it must say so and must not invent results.

## Option 2: Run it on your computer

### 1. Get the project

Install Python 3, open a terminal, and run:

```bash
git clone https://github.com/daoba5201314-star/doc-natural-check.git
cd doc-natural-check
```

The core audit script uses the Python standard library; no additional Python packages are required.

### 2. Audit a file

Replace the example path with the path to your document:

```bash
python3 scripts/check_doc.py --output-language en path/to/document.docx
```

On Windows, if `python3` is not recognized, try:

```powershell
py scripts/check_doc.py path/to/document.docx
```

### 3. Choose an audit mode

```bash
python3 scripts/check_doc.py --json --mode academic --output-language en path/to/thesis.docx
python3 scripts/check_doc.py --json --mode report path/to/report.docx
python3 scripts/check_doc.py --json --mode casual path/to/notes.txt
```

- `academic`: academic writing; more tolerant of common formulaic phrases.
- `report`: general reports; the default mode.
- `casual`: informal writing.

You can ignore selected rule groups when appropriate:

```bash
python3 scripts/check_doc.py --ignore cliche,uniform --output-language en path/to/document.docx
```

## How to read the results

Review each finding's **severity, rule, evidence, location, and recommendation**. Do not focus only on a total count.

- **high**: prioritize verification. This often indicates a concrete character or residue signal.
- **medium**: check the file's origin and surrounding context.
- **low**: a style or formatting suggestion. It may reflect normal writing and is not proof of AI authorship.

After reviewing a finding:

1. Open the original document and verify the reported location.
2. Remove zero-width characters or chat residue only when they are genuinely unintended.
3. For creator names, timestamps, editing time, and revision metadata, verify the true source. Do not rewrite metadata to make a file look human-created.
4. Change style or paragraph patterns only when they genuinely harm clarity or quality.
5. Run the audit again after making permitted changes.

## Language behavior

The script detects the **document language** automatically and applies Chinese rules, English rules, or both for mixed documents. The language used to explain results should follow the user's conversation language.

For example, if you ask in English to audit a Chinese thesis, the document is checked with Chinese rules while the findings are explained in English. Original Chinese evidence should remain visible, with an English explanation alongside it.

Choose the presentation language independently with `--output-language zh|en`. The JSON report keeps legacy fields for compatibility and adds a `localized` object. For English output, read `localized.summary`, `localized.error`, and `localized.findings`; original evidence is preserved, and each translated finding includes its original message for traceability. The HTTP API and MCP tool also accept `output_language: "en"`.

## Repair after the audit

Audit first, then decide whether to repair. The agent must show the selected changes, locations, and possible impact, and wait for your approval.

The current repair script supports these explicit operations:

\`\`\`bash
python3 scripts/repair_doc.py report.docx --json --remove-zero-width
python3 scripts/repair_doc.py report.docx --normalize-spaces
python3 scripts/repair_doc.py notes.txt --remove-zero-width --trim-trailing-whitespace
\`\`\`

- \`--remove-zero-width\`: remove U+200B and embedded U+FEFF.
- \`--normalize-spaces\`: normalize full-width spaces after approval; leading full-width spaces in Word paragraphs are converted to first-line indentation where possible.
- \`--trim-trailing-whitespace\`: trim trailing spaces and tabs on TXT/MD lines.
- By default, the output is \`<filename>_repaired.<extension>\`; use \`--output\` to choose another path.
- Existing output files are never overwritten. The source remains unchanged.

Wording, paragraph organization, and heading-style changes require an agent with real document-editing capability and your approval of the specific plan. Re-audit the result and provide a change summary and separate output copy.

Authorship, creation timestamps, revision history, citations, formulas, and provenance are not automatically rewritten. Do not mechanically rewrite prose to reduce AI-style signals.

See the [Bilingual Repair Guide](REPAIR_GUIDE_BILINGUAL.md) for details.

## What if authenticity information looks unusual?

If the audit flags authorship, timestamps, revision history, template provenance, or citations, the skill will not automatically assume wrongdoing or change those records. It explains the evidence and possible causes, then guides you through verification.

Useful evidence may include the original file, trusted version history, cloud history, or original references. Correct a field only when you confirm it is inaccurate and have reliable evidence. If it cannot be verified, preserve the record and explain the facts truthfully when needed.

**Important:** The skill never fabricates authorship, timestamps, revision history, or provenance to reduce detection signals. An empty author field, timestamp difference, or missing revision history alone does not prove misconduct.

## File privacy

When running locally, the file is processed on your own computer. Before using a third-party AI platform or online service, review its file-handling and privacy policy. Do not upload sensitive personal, academic, identity, or unpublished material unless you are comfortable with that service's handling of it.

The repository's web-upload entry is a controlled test design. It requires server configuration and an access token; it is not a public, anonymous upload service. Never share access tokens, passwords, or verification codes.

## Troubleshooting

When asking for help, provide:

- Your operating system (Windows, macOS, or Linux);
- The command you ran (remove personal file paths if needed);
- The complete error message;
- The file format and approximate file size.

Do not send sensitive source documents, access tokens, passwords, or verification codes.

Project home: https://github.com/daoba5201314-star/doc-natural-check
