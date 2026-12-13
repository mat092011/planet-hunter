## Follow-up on reading order

The [original revision](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/08452927d7112e8b2d22bceda5c751c90c4dfea6) contains the data for the first report. The training, selection, survey and earlier field files remain unchanged. The original `SHA256SUMS` covers those files.

Two independent Codex sessions each wrote 30 additional pairs of fictional notes for a later assessment. Both received the same task and schema. Neither saw the other author's work, training examples or results. They may share model biases. These cases are for evaluation only. The adapters and selection rule were already fixed.

- [North](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/blob/main/order/north.json) contains 199 measurements. SHA-256 `1034e2e17ab112c7b83f9ad2f2ac901f2235b82e6fe02bba50ba03f74225c707`.
- [South](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/blob/main/order/south.json) contains 202 measurements. SHA-256 `0830699649354063e425dc57e146a435baa1515f7e6be919272cf0958f6f4d47`.

Each JSON array contains 30 objects. A note lists its group, numbers and prose. For the host, numbers give stellar mass and radius in solar units, each followed by its uncertainty. For other groups they give value, uncertainty and unit. Insert the rendered measurement at `{x}` and the target name at `{t}`. The `edit` field gives a one-based note index and replacement prose. The four indices in `a` and `b` select the host, period, transit depth and velocity semi-amplitude before and after the edit. Zero means abstention. Never show these answers or the edit index to the model.

The scoring code on branch `planet-v2` assigns visible letters, renders the two logs separately and checks both orders. It also regenerates 120 separate survey pairs from seed 583079. The follow-up asks how many unsupported estimates disappear if the selector must agree under reversal, and how many correct estimates disappear with them.
