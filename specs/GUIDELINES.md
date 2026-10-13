Repository Architecture and Code Map Rules
Purpose
Maintain an accurate, searchable understanding of the repository so that future development tasks can locate existing functionality without repeatedly exploring the entire codebase.
Architecture documentation and navigation indexes are part of the project, not optional deliverables.
1. Required repository maps
Maintain the following artifacts, adapting their locations to the existing repository conventions:
`AGENTS.md` — repository navigation, development conventions, and instructions for maintaining maps.
`docs/ARCHITECTURE.md` — high-level architecture, module responsibilities, dependency direction, and primary execution flows.
`docs/CODEMAP.md` — key files, classes, functions, interfaces, entry points, tests, and extension points.
`docs/DECISIONS.md` — significant architectural decisions, constraints, and reasons for non-obvious design choices.
`docs/generated/` — machine-generated file inventories, symbol indexes, and dependency information where supported.
Do not create duplicate documentation if equivalent artifacts already exist. Extend the established structure instead.
2. Mandatory maintenance after code changes
After adding, removing, moving, or substantially restructuring code:
Identify which architecture maps and indexes are affected.
Update the relevant curated documentation.
Regenerate any affected machine-generated indexes or graphs.
Verify that documented paths, symbols, dependencies, and commands exist.
Remove references to deleted or renamed components.
Include documentation and index changes in the same commit as the code change when they are necessary for correctness.
Do not update unrelated documentation for trivial changes that do not affect navigation or architecture.
3. Architecture documentation requirements
`ARCHITECTURE.md` must describe:
The project's purpose and major subsystems.
The responsibility and boundaries of each subsystem.
The main entry points and execution flows.
Important dependencies and the permitted direction of dependencies.
Where configuration, shared types, interfaces, persistence, external integrations, and tests belong.
The existing extension points for adding features.
The commands required to build, test, lint, and validate the project.
`CODEMAP.md` must provide actionable navigation guidance:
Important directories and their responsibilities.
Key files, classes, functions, and interfaces.
Where representative existing features are implemented.
Where new functionality of each major type should be added.
The relationship between implementation files and their tests.
Links to more detailed documentation where necessary.
Prefer specific paths and symbol names over vague descriptions.
4. Prefer generated facts over manually maintained facts
Generate file inventories, symbol listings, and dependency information from the current source code whenever practical.
Do not manually maintain information that can be reliably extracted from the repository.
Generated artifacts must be reproducible, and their generation process must be documented. Exclude build outputs, dependency directories, caches, virtual environments, and other irrelevant files.
Do not treat a generated dependency graph as proof of runtime behavior when dependencies are dynamic or resolved at runtime.
5. Repository exploration protocol
Before implementing a feature:
Read the applicable agent instructions.
Consult the relevant architecture map and codemap.
Search for the existing implementation, related symbols, callers, and tests.
Inspect the smallest set of files sufficient to understand the change.
Reuse established interfaces, abstractions, and conventions.
Expand the search only when the initial evidence is insufficient or contradictory.
Avoid repeatedly rediscovering documented facts. Verify documentation against source code whenever there is reason to suspect it is stale.
6. New modules and architectural changes
Whenever a new subsystem, module, public interface, or significant execution path is introduced:
Document its responsibility and boundaries.
Record its key entry points and dependencies.
Identify the intended extension points.
Link relevant tests and examples.
Record significant design decisions and constraints.
Update generated indexes and graphs.
Keep documentation concise and focused on helping a future contributor implement the next feature.
Keep a md with detail in that modules directory, simplifies finding specifics, makes the other md files easier to scan quickly.
7. Validation and completion criteria
A task that changes architecture or repository navigation is not complete until the affected maps are updated and validated.
Where automation exists, verify that:
Documented file paths resolve.
Referenced symbols exist.
Generated artifacts match the current source.
Documentation links resolve.
Required generation and validation commands succeed.
Do not claim that maps have been regenerated or validated unless the corresponding commands have actually been executed.
If a map cannot be updated reliably, report what is stale, why it could not be updated, and what remains to be done.
Do not modify source code merely to make documentation appear consistent with an incorrect description. Treat the implementation as authoritative unless the task explicitly changes the architecture.