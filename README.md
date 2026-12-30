# Network Demon

A local-first contact manager for Mac. Use Chat to remember how you met someone,
find connections across your network, and review details from notes, recordings and photos.

## Quick start

Install [uv](https://docs.astral.sh/uv/) and the Xcode Command Line Tools, then run these commands from the repository root.

```sh
uv sync --locked
bash mac/build.sh
open "runs/Network Demon.app"
```

For optional face recognition, build with `bash mac/build.sh --faces` and open
`runs/faces/Network Demon.app`. Keep the checkout in place because the app uses its Python environment.

[Local model setup](docs/GUIDE.md#try-it) · [Mac and phone setup](docs/PHASE15.md) · [All documentation](docs/README.md)
