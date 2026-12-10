# Working on Geology Simulator

This is a scientific workbench, not a reproduction of proprietary source or a claim of field-calibrated simulation. Public references describe observable workflows. Keep unknown internals unknown.

- Pick or create one scoped ticket before starting. Own one branch/worktree per change. Do not use a production server tree as a worktree.
- Record issue ID, contract and units, phase, exact commands, commit SHA, evidence, limitations, and next action. Keep live agent board disposable. Linear is the coordination record once connected; GitHub is the technical record.
- Owner boundaries: Science owns assumptions and numerical targets; Kinematics owns tectonic mapping; Landscape owns erosion/transport; UX owns editor and rendering; Performance owns measured workloads; QA owns independent fixtures and acceptance. Release captures the actual app on a cold start. Implementers do not approve their own evidence.
- Run `node --test`. Add tests with every model change. No secrets, private inputs, interview logs, or vendor assets in commits. Don't silently publish reports, media or data.
- Maintainer makes routine engineering calls. User is the final acceptance authority. See docs/PROGRAM.md.
