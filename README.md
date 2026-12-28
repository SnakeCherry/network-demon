# Network-Demon

A local CLI for reviewing networking notes. Python 3.11+ and SQLite are sufficient
for capture and search. Interpretation uses a local llama.cpp server.

## Try it

Run from the repository root. Use synthetic notes while evaluating a model.

```sh
python3 -m unittest
printf '%s\n' 'Jon Lee joined Barclays from HSBC. Research him but do not reach out.' |
  python3 -m network_demon note --offline
python3 -m network_demon notes
```

Start your trusted llama.cpp build in a separate terminal. Replace the model
path with the first GGUF shard. Keep all shards together.

```sh
llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080 -c 4096 -ngl 99 --reasoning off
```

Use the captured note ID below. Inspect the evidence and proposal before
accepting. Use `reject 1` to discard the proposal while keeping the source.

```sh
python3 -m network_demon interpret 1
python3 -m network_demon notes
python3 -m network_demon accept 1
python3 -m network_demon contacts
python3 -m network_demon search Jon Barclays
python3 -m network_demon tasks
```

For later encounters, supply an existing ID with `note --contact 1`. Without
an ID, accepting a named proposal creates a separate contact. An opt-out
affects only the chosen record after acceptance. It cancels pending drafts.
The conservative English rules can overblock or miss wording. Evidence checks
verify substrings, not who said what. Reject incorrect proposals and capture
a corrected note. Search matches all terms within one accepted encounter.

Notes and decisions persist as plaintext in ~/.network-demon/notes.sqlite3.
The queue records requests only. No worker sends messages, performs research
or fires reminders. Voice transcription and Telegram are future work.
DESIGN.md describes the broader plan.
