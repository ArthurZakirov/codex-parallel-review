# Review placement before editing {targets}

Inspect the tree with `rg --files` or `find`, then read comparable modules. Trace the proposed workflow from invocation to result. For new boundaries, consult the placement matrix at `{guide}`.

Check the proposed tree against these ownership rules before registering paths.

For each proposed new or moved path, compare the names of its immediate siblings.
Identify what each name tells a maintainer about where the next item belongs and resolve competing placement criteria before editing.
For a proposed loose file beside a category directory, inspect that directory's children and compare their purpose with the file's intended consumer.
Compare the proposed nesting with the same responsibility in peer components and preserve differences that serve an identifiable purpose.

- **Application orchestration.** The application sequences core operations and calls to ports. Trace which inputs it acquires, which decision it asks core to make, and which resulting action it sends to a port.
- **Proposed paths.** For each new single-purpose module, name its intended primary public function or class in the placement entry. Derive the filename from that symbol. A provider-named client module should expose that client. For a standalone adapter function use the action name, retaining provider context where it identifies the implementation.
- **Invocation.** Sketch the handler's call site. After parsing, invoke one application operation and present its result. A handler may construct a use-case object with named inputs and call its `run()` method, or call a configured function directly. The method or function owns the actual sequence. Bind concrete adapters in composition. If the handler first calls a factory and then invokes the returned callable, revise the design so it receives or imports the configured operation instead. Keep credentials and service access lazy so help and parsing work independently.
- **Input acquisition.** Distinguish data supplied in the invocation from a reference identifying data to retrieve. When retrieval is a step of the use case, have the application invoke an input-source port. Place file, stream and remote reads in concrete adapters.
- **Replaceable caller.** Trace a second caller using a different source. It should invoke the same application operation without repeating any retrieval, processing or update steps.
- **External systems.** Give independently replaceable systems their own adapter modules. Translate application requests into the provider's wire format and supply transport credentials there.
- **Substitute the mechanism.** Sketch how the same caller would use the capability through a different protocol or execution mechanism. Keep the port inputs, results and failure semantics meaningful for both. Bind implementation-only credentials, wire formats and invocation options at the adapter boundary. Name the concrete adapter for the provider or protocol it actually implements. Use the alternative as a design check and implement only requested bindings.
- **Failure ownership.** For expected failures touched by the change, identify the violated rule or failed capability and the caller that acts on it. Place business failures beside their domain rule and use-case or port failures beside the consumer contract.
- **Failure dependencies.** Adapters may import inward-owned failure types. Keep provider exceptions and invocation-specific responses at their respective boundaries.
- **Failure translation.** Carry an existing failure through unchanged while its meaning fits. Plan translation where the receiving contract requires a different meaning, representation or disclosure.
- **Failure distinctions.** Introduce distinct failure types only for distinctions a caller needs.
- **Port contracts.** Before choosing adapter paths, write the consumer's required capability, inputs and result in the consumer's vocabulary. Declare that named contract with the application and use it at the call site.
- **Port modules.** Plan a dedicated, consumer-owned module for port declarations. The use-case implementation imports its contracts from that module. Group closely related contracts in one module, such as `application/ports.py`; use capability-specific modules under `ports/` when separate groups warrant it. Keep concrete adapter dependencies and startup wiring outside the port modules.
- **Python records.** Use dataclasses for structured values passed into or returned from functions. Identify the function that consumes or produces each record. Keep plain scalar inputs and results when they already express the contract.
- **Python runners.** Give the class that executes a use case an explicit typed constructor for its injected dependencies.
- **Python port implementation.** For a new Python use case with external services, define narrow, application-owned `typing.Protocol` interfaces with named methods. Inject adapter instances into the use-case object's constructor. Put provider clients and configuration on each concrete adapter. Have the adapter implement the protocol method directly; use structural typing without requiring adapter inheritance. Configure the objects in composition and inject them once. Keep business-purpose names on the port type and its use-case field. A reusable provider's class and module identify its technology; its method can use a neutral operation such as `read()`. This permits a configured reader to satisfy a purpose-specific port without a pass-through function.
- **Port coverage.** Walk each externally performed step explicitly requested by the user, including prerequisite data or credential acquisition. For each, record the named application port, the line of the proposed workflow that calls it, and its provider binding in the placement design. Keep distinct requested steps visible as separate capabilities even when one supplies an input to the next.
- **Composition.** Put the bindings in a separate composition module. The invocation handler imports the configured use case.
- **Provider operations.** For each concrete implementation, name both the module and its primary function or class for the provider and the reusable operation it actually performs. Check its parameters, return value, errors and validation: could a second use case perform the same provider operation without adopting the first consumer's terminology or data conventions? Keep selection of the resource and interpretation of its value on the consumer side. Bind configured resource identifiers and implementation to the named port in composition.
- **Substitution check.** Write the smallest fake for the consumer port. When a caller needs a particular value, its fake can simply return that value. Provider region, storage address and deployment-specific resource name belong in the binding. Keep these details out of the application signature.
- **Core policy.** Place decision criteria and mappings from outcomes to intended actions in core. For each outbound port, sketch the arguments: supply the already-decided action or target value. Its adapter should implement the external operation without interpreting the project's business outcome.
- **Prompt resources.** When instructions encode a domain decision, store them in a dedicated Markdown resource in core alongside the policy they express. Load the resource independently of the current directory.
- **Request assembly.** Core defines the semantic request, including trusted instructions and user data. The application passes that request to the port. Provider-specific serialization belongs in the adapter.
- **Boundary types.** Check each port input and result.
  - Identify who defines its meaning and whether changing providers would require changing the inner type or port signature.
  - Reuse a provider-independent core or application value when it expresses the contract. The adapter can import it and translate it at the edge.
  - Introduce a separate representation when translation addresses a concrete difference in shape or meaning.
- **Directories.** Review every ownership group in the proposed tree. When the feature has both domain policy and a use case, group pure decisions and transformations under core, and use-case sequencing under application, alongside the adapters. Follow established project names. Give each package concrete work to own.
- **Repository root.** For a new single-entry executable, reserve the root's source-file slot for its launch script. Keep project metadata such as dependency manifests at their conventional locations. Assign every other source module to its owning package, including composition, deployment settings and failure contracts. Split a catch-all module when its contents have different owners.
- **Direct provider binding.** Compare the required port method and the proposed adapter method before introducing a second concrete object. Bind fixed resource selectors on the adapter instance so its operation can satisfy the port directly. Keep resource-specific validation with the consumer. Introduce a translating object only for a distinct responsibility that remains after configuration; explain that responsibility in the plan.
- **Delegation.** Bind dependencies to the actual application operation at startup. Trace its caller and remove any proposed function or class whose sole job is to build or forward to another callable. Preserve entry points required by an external contract.

For each target submit a JSON object with string fields `path`, `responsibility`, `rationale` and either `evidence` (a comparable existing file) or `design` (flow, owner and dependency direction). Submit the following as its own shell tool call, with your JSON array in place of `[...]`.

```sh
{plan_start}[...]{plan_end}
```

Retry the revised patch using `apply_patch`.
