# ORBits V2 feature status

| Capability | V1 today | V2 status |
|---|---|---|
| Text and Gemini Live voice | Available | Task dictation, editable transcript and revision |
| Screen sharing and screen-aware tools | Available with user action | Existing path only; no general observation service |
| Typed plans | Not available | Local or Gemini, up to eight steps |
| Authorization policy | Tool-specific behavior | Desktop tasks panel and Windows adapter |
| Desktop input | Pet dragging only | Cross-window plans, physical Drive gestures, accessible buttons and edit replacement |
| Execution modes | Not available | Preview, guide, background, foreground Drive |
| Providers | Gemini Live | No V2 provider abstraction yet |
| MCP | Not available | Local stdio client requests, reviewed in the pet |
| OCR/accessibility | Not available as a general service | Windows UI Automation and local OCR |
| Memory | No V2 memory | Editable local notes and temporary MCP inbox |

The nine-pet concept and agent-provider companions are separate from model
provider support: a pet's artwork does not imply that its vendor's API is
implemented.

## Skydive comparison

The [OpenAI user guide](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows)
describes Windows and Mac support, speech and typing, guidance, an independent
cursor and actions while the user is speaking. ORBits implements Windows
guidance, typed and dictated goals, UI Automation background actions and
foreground movement of the real pointer. It requires a reviewed plan before
execution. It does not implement a separate virtual cursor, macOS automation,
continuous inference from unfinished speech or operation on arbitrary pixels.
This comparison covers observable behavior only.
