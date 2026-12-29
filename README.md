# ai-file-organizer

[![CI](https://github.com/OWNER/ai-file-organizer/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/ai-file-organizer/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A small, safe command-line utility that sorts a cluttered folder into readable categories and month folders. It can also ask a local Ollama model or an OpenAI-compatible API to suggest clearer filenames.

## Features

- Organizes top-level files into `Category/YYYY-MM/` folders using file extension and modification date.
- Dry run is the default. Files move only when you pass `--apply`.
- Resolves filename collisions by adding ` (1)`, ` (2)`, and so on; it never overwrites a file.
- Optional LLM filename suggestions. The original extension is retained and returned names are sanitized.
- No LLM is needed for normal organization. The API call sends the existing filename (not file contents).

## Requirements and installation

Python 3.9 or later is required.

```bash
git clone https://github.com/OWNER/ai-file-organizer.git
cd ai-file-organizer
python -m venv .venv
```

Activate the virtual environment, then install the terminal output dependency:

```bash
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
```

## Usage

Run from the repository root using Python's module invocation:

```bash
# Preview the proposed type/month folders (default; no files are changed)
python -m src.ai_file_organizer ~/Downloads

# Preview a different layout
python -m src.ai_file_organizer ~/Downloads --by type
python -m src.ai_file_organizer ~/Downloads --by date

# Apply the move plan after reviewing it
python -m src.ai_file_organizer ~/Downloads --apply

# Explicit dry run always wins if both flags are present
python -m src.ai_file_organizer ~/Downloads --apply --dry-run
```

The `type-date` layout looks like:

```text
Downloads/
├── Documents/
│   └── 2026-03/
│       └── invoice.pdf
└── Images/
    └── 2026-03/
        └── photo.jpg
```

Only files directly inside the selected directory are considered; existing subdirectories are left alone. The date is the file's last-modified date.

### Optional filename cleanup

Install and start [Ollama](https://ollama.com/) locally, then pull a model:

```bash
ollama pull llama3.2
python -m src.ai_file_organizer ~/Downloads --rename --apply
```

For an OpenAI-compatible service, configure its model and endpoint. Set the key in the environment rather than on the command line:

```bash
# Linux/macOS
export OPENAI_API_KEY="your-key"
# Windows PowerShell
$env:OPENAI_API_KEY = "your-key"

python -m src.ai_file_organizer ~/Downloads --rename --provider openai-compatible \
  --model gpt-4o-mini --endpoint https://api.openai.com/v1 --apply
```

You can use another key variable name with `--api-key-env`. LLM naming requests contain only the current filename. Without `--apply`, suggested names and destinations are previewed without modifying files.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Contributing

Issues and pull requests are welcome. Please keep the default workflow safe, add or update unit tests for behavior changes, and document new options in this README. Before opening a pull request:

1. Create and activate a virtual environment.
2. Install dependencies with `python -m pip install -r requirements.txt`.
3. Run `python -m unittest discover -s tests -v`.
4. Describe the change and any platform-specific behavior in the pull request.

## License

Distributed under the MIT License. See [LICENSE](LICENSE).
