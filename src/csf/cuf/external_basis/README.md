# CSF-CUF: External Transverse Basis - v1

Version: 2026-09-29

This extension concerns only the **`cuf.basis`** key in the YAML case configuration.

It adds an alternative to internal basis names: the path to an external Python file.

It does not modify internal bases, the solver, the longitudinal formulation, materials, equilibration, bond, or blender. The handling of `cuf.segments` remains unchanged.

## Configuration

The internal configuration remains unchanged:

```yaml
cuf:
  basis: scaled_maclaurin
  order: 8
```

For an external basis:

```yaml
cuf:
  basis: ./my_expansions/custom_basis.py
  order: 8
```

`order` and any optional `basis_options` are passed through the same `CUFBasisPlugin.build()` method used by internal bases. They are neither reinterpreted nor replaced by the loader.

The `custom_scaled_maclaurin.py` file in this directory provides a ready-to-use example: it uses the same numerical basis and the same quadrature requirements as the internal version. It does not introduce a new mathematical approximation.

By copying it alongside an existing YAML case file, only that single key needs to be changed:

```yaml
cuf:
  basis: ./custom_scaled_maclaurin.py
  order: 8
```

The rest of the YAML case remains unchanged. No new structural problem is provided: loads, geometry, and boundary conditions remain those of the selected case.

## Path Rules

Relative paths in `cuf.basis` are resolved relative to the directory containing the **YAML case file**, not relative to the directory from which `csf-cuf` is executed.

Absolute paths, `./...`, `../...`, and paths containing `~` are accepted.

A name such as `custom_basis.py` is recognized as a file even without `./`.

The form `./custom_basis` also works without a suffix: its contents must still be Python source code.

A name without a suffix or path separator, such as `scaled_maclaurin`, remains a registry name.

Path capitalization is preserved; the filesystem rules of the operating system in use apply.

The YAML parser resolves the path but **does not execute** the module. Loading takes place when the plugin is requested. A missing file raises an error: no internal basis is selected as a fallback.

For direct Python calls, `get_cuf_basis_plugin()` also accepts `Path` objects. A relative path passed directly to this function, without going through `load_case()`, is interpreted relative to the current working directory.

## External Module Contract

The same module registration mechanism used by modules in `csf.cuf.expansions` applies:

```python
from csf.cuf.core.basis_plugins import CUFBasisPlugin, register_cuf_basis_plugin

register_cuf_basis_plugin(
    CUFBasisPlugin(
        name="my_basis",
        builder=my_builder,
        section_gauss_minimum=my_section_gauss_minimum,
        longitudinal_transverse_degree=my_transverse_x_degree,
    )
)
```

The module must register **exactly one plugin** during import. This rule ensures unambiguous selection using the path alone: zero or multiple plugins cause an error reporting the names found, rather than arbitrarily selecting one.

No new mandatory factory or class name is introduced.

The builder signature remains:

```python
def my_builder(*, order, section_provider, continuous_section_field, options):
    ...
```

The returned object must satisfy the transverse interface already required by the solver: basis size, values, and derivatives.

Optional methods, including explicit dependence on `x`, remain unchanged.

The loader makes no assumptions about whether the basis is Maclaurin, Legendre, or Lagrange.

The two quadrature callbacks remain those declared by the plugin; their meaning and the checks already implemented in `CUFBasisPlugin` are unchanged.

This extension does not establish the mathematical correctness of an external plugin or invent its integration requirements.

## Isolation and Importing

Registration of an external file is collected separately from the internal registry.

An external plugin can therefore be named `scaled_maclaurin` without replacing the internal plugin, even if it uses `replace=True`.

Two files with the same name in different directories remain distinct. External plugins are selected through their paths; they do not become new global registry aliases.

Each resolved path is loaded only once per process. The plugin remains cached, while its builder can be called with different orders and contexts.

After modifying a module that has already been loaded, restart the Python process; no hot-reload mechanism is implemented.

The module is inserted into `sys.modules` before execution, so it can normally use `dataclass` and module introspection.

A failed import removes its own incomplete entry and restores the registration context. Import errors preserve their original cause.

The loader does not modify `sys.path` or turn a file into a package. For auxiliary dependencies, use modules or packages that are normally importable in the environment.

External files are executed as ordinary Python code: **use trusted code only**. Registry isolation is not a security sandbox.

## Files Involved

Existing files modified:

- `src/csf/cuf/case.py`: resolution of the top-level `cuf.basis` key only.
- `src/csf/cuf/core/basis_plugins.py`: name/path selection and registration routing during an external import.

Files added:

- `src/csf/cuf/core/external_basis.py`: loader and path resolution.
- `tests/test_cuf_external_basis.py`: targeted tests.
- `cuf/examples/external_basis/custom_scaled_maclaurin.py`: external example.
- This document.

`CUFBasisPlugin.build()`, its two quadrature methods, internal discovery, and configuration classes remain unchanged.

There are no changes to `engine.py`, `numerics.py`, `basis.py`, or the longitudinal expansion modules.

## Verification

From the repository root, in the project's Python environment with `pytest` installed:

```bash
python -m pytest -q tests/test_cuf_external_basis.py
```

**48 targeted tests passed** in the preparation environment, running against an isolated copy of the modules involved.

They cover YAML parsing, loading, context and options forwarding, callbacks, duplicate names, caching, nested and concurrent imports, errors, and compatibility with internal paths.

Discovery of concrete bases is isolated using a fixture: these tests **do not constitute a rerun of the entire repository test suite or the CSF-CUF structural benchmarks**.

Python syntax and patch application against a copy of the base files were also verified.

The abstract syntax tree (AST) comparison confirms that, among existing definitions, only `load_case`, `register_cuf_basis_plugin`, and `get_cuf_basis_plugin` have changed.

The `.cuf.npz` export is not extended: the requirements of the existing compiler remain in force.

Loading an external basis does not, by itself, guarantee that a new basis family can be exported to the checkpoint format.

## Base File References

The changes were prepared against the `main` branch sources consulted on September 29, 2026:

- `case.py`: header `normalized longitudinal partition v25 - 2026-09-21`.
- `basis_plugins.py`: header `ContinuousSectionField context v25.1 - 2026-08-30`.

Sources consulted:

- https://github.com/giovanniboscu/continuous-section-field
- https://raw.githubusercontent.com/giovanniboscu/continuous-section-field/main/src/csf/cuf/case.py
- https://raw.githubusercontent.com/giovanniboscu/continuous-section-field/main/src/csf/cuf/core/basis_plugins.py
- https://raw.githubusercontent.com/giovanniboscu/continuous-section-field/main/src/csf/cuf/expansions/scaled_maclaurin.py
- https://raw.githubusercontent.com/giovanniboscu/continuous-section-field/main/src/csf/cuf/solver/compiled_field.py
