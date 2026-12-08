"""
Matrix & Vector Calculator with Memory Management
Version: Python 3.13
Run in terminal: python -m streamlit run "Linear Algebra Calculator.py"
"""

import copy # for deepcopy functionality
import os # for shutdown functionality
import signal # for shutdown functionality
from typing import Any # used for type hints and conditional checks
import pandas as pd # for manipulating and displaying data, especially with streamlit
import streamlit as st # for creating a webpage to operate calculator. Creates and manages GUI and object data using buttons, entry boxes, and other functionalities.


# ==============================================================================
# 1. DATA MODELS
# ==============================================================================

class Memory:
    def __init__(self):
        self.memory: dict[str, Any] = {}                 # Active workspace
        self.deep_memory: dict[str, dict[str, Any]] = {}  # Locked snapshots

    def store(self, obj_name: str, item: Any) -> None:
        self.memory[obj_name] = item

    def get(self, obj_name: str) -> Any:
        return self.memory.get(obj_name)

    def rename(self, old_name: str, updated_name: str) -> bool:
        """Rename an existing item without losing its insertion order."""
        updated_name = updated_name.strip()
        if not updated_name or old_name not in self.memory or updated_name in self.memory:
            return False
        # Rebuild dict to preserve position in the sidebar list
        self.memory = {
            (updated_name if k == old_name else k): v
            for k, v in self.memory.items()
        }
        return True

    def delete(self, obj_name: str) -> None:
        self.memory.pop(obj_name, None)

    def clear(self) -> None:
        self.memory.clear()

    def save(self, snapshot_name: str = "Checkpoint_1") -> None:
        """Freeze a deep copy of current memory so later edits don't alter it."""
        self.deep_memory[snapshot_name] = copy.deepcopy(self.memory)

    def load(self, snapshot_name: str = "Checkpoint_1") -> bool:
        """Restore active memory from a saved snapshot."""
        if snapshot_name in self.deep_memory:
            self.memory = copy.deepcopy(self.deep_memory[snapshot_name])
            return True
        return False


class Matrix:
    def __init__(self, n: int, m: int, elements: list[list[float | int]]):
        if n < 0 or m < 0:
            raise ValueError("Matrix dimensions must be non-negative.")
        if len(elements) != n:
            raise ValueError(f"Expected {n} rows, but got {len(elements)}.")
        if any(len(row) != m for row in elements):
            raise ValueError(f"All rows must have exactly {m} columns.")
        if n == 0 and m != 0:
            raise ValueError("A matrix with 0 rows must also have 0 columns.")

        self.n = n
        self.m = m
        self.elements = elements

    def __str__(self) -> str:
        if not self.elements:
            return "[]"

        truncate = (self.n * self.m) > 1000
        edge = 3

        row_indices = (
            list(range(edge)) + [None] + list(range(self.n - edge, self.n))
            if truncate and self.n > 6 else list(range(self.n))
        )
        col_indices = (
            list(range(edge)) + [None] + list(range(self.m - edge, self.m))
            if truncate and self.m > 6 else list(range(self.m))
        )

        # Format floats like NumPy (e.g., 1.0 -> '1.') and build visible grid
        def fmt(val: float | int) -> str:
            if isinstance(val, float):
                return f"{val:g}." if val.is_integer() else f"{val:.4g}"
            return str(val)

        grid = [
            ["..."] if r is None else [
                "..." if c is None else fmt(self.elements[r][c])
                for c in col_indices
            ]
            for r in row_indices
        ]

        col_widths = [
            max((len(row[c]) for row in grid if row != ["..."]), default=3)
            for c in range(len(col_indices))
        ]

        lines = []
        for idx, row in enumerate(grid):
            prefix = "[" if idx == 0 else " "
            suffix = "]" if idx == len(grid) - 1 else ""
            if row == ["..."]:
                lines.append(f"{prefix} ...{suffix}")
            else:
                padded = " ".join(f"{val:>{col_widths[c]}}" for c, val in enumerate(row))
                lines.append(f"{prefix}[{padded}]{suffix}")

        return "\n".join(lines)

    @classmethod
    def from_elements(cls, elements: list[list[float | int]]) -> "Matrix":
        n = len(elements)
        m = len(elements[0]) if n > 0 else 0
        return cls(n, m, elements)

    @property
    def transpose(self) -> "Matrix":
        transposed_elements = [list(col) for col in zip(*self.elements)]
        return Matrix(self.m, self.n, transposed_elements)

    def __add__(self, other_matrix: object) -> "Matrix":
        if not isinstance(other_matrix, Matrix):
            return NotImplemented
        if self.n == 1:
            raise ValueError("Use vector addition for 1-row matrices.")
        if self.n != other_matrix.n or self.m != other_matrix.m:
            raise ValueError("Matrix addition is not defined for different dimensions.")

        sum_result = [
            [val_a + val_b for val_a, val_b in zip(row_a, row_b)]
            for row_a, row_b in zip(self.elements, other_matrix.elements)
        ]
        return Matrix(self.n, self.m, sum_result)

    def __mul__(self, other: object | float | int) -> "Matrix":
        """Triggered by `*` for scalar or element-wise (Hadamard) multiplication."""
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.scale(other)

        if not isinstance(other, Matrix):
            return NotImplemented

        if self.n != other.n or self.m != other.m:
            raise ValueError("Element-wise multiplication is not defined for these dimensions.")

        product_result = [
            [val_a * val_b for val_a, val_b in zip(row_a, row_b)]
            for row_a, row_b in zip(self.elements, other.elements)
        ]
        return Matrix(self.n, self.m, elements=product_result)

    def __rmul__(self, other: float | int) -> "Matrix":
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.scale(other)
        return NotImplemented

    def __matmul__(self, other_matrix: object) -> "Matrix":
        """Triggered by `@` for true matrix multiplication."""
        if not isinstance(other_matrix, Matrix):
            return NotImplemented

        if self.m != other_matrix.n:
            raise ValueError("Matrix multiplication is not defined for these dimensions.")

        other_cols = list(zip(*other_matrix.elements))
        product_result = [
            [sum(val_a * val_b for val_a, val_b in zip(row_a, col_b)) for col_b in other_cols]
            for row_a in self.elements
        ]
        return Matrix(self.n, other_matrix.m, elements=product_result)

    def dot_product(self, other_matrix: "Matrix") -> float | int:
        if not isinstance(other_matrix, Matrix):
            raise TypeError(f"Expected a Matrix, got {type(other_matrix).__name__}.")

        hadamard_matrix = self * other_matrix
        return sum(sum(row) for row in hadamard_matrix.elements)

    def scale(self, factor: float | int) -> "Matrix":
        if not isinstance(factor, (int, float)) or isinstance(factor, bool):
            raise TypeError(f"Scale factor must be a number, got {type(factor).__name__}.")

        scaled_elements = [
            [val * factor for val in row]
            for row in self.elements
        ]
        return Matrix(self.n, self.m, elements=scaled_elements)

    def slide(self, s: float | int) -> "Matrix":
        if not isinstance(s, (int, float)) or isinstance(s, bool):
            raise TypeError(f"Slide offset must be a number, got {type(s).__name__}.")

        slid_elements: list[list[float | int]] = [
            [val + s for val in row]
            for row in self.elements
        ]
        return Matrix(self.n, self.m, elements=slid_elements)


class Vector:
    __slots__ = ("components",)

    def __init__(self, components: list[int | float]) -> None:
        if any(not self._is_number(x) for x in components):
            raise TypeError("All vector components must be int or float.")
        self.components = list(components)

    @staticmethod
    def _is_number(val: object) -> bool:
        return isinstance(val, (int, float)) and not isinstance(val, bool)

    @property
    def dimension(self) -> int:
        return len(self.components)

    @property
    def magnitude(self) -> float:
        """Euclidean norm (L2 length) of the vector."""
        return sum(x * x for x in self.components) ** 0.5

    def __len__(self) -> int:
        return len(self.components)

    def __repr__(self) -> str:
        return f"Vector({self.components!r})"

    def __str__(self) -> str:
        if not self.components:
            return "[]"

        truncate = len(self.components) > 100
        edge = 3
        items: list[int | float | None] = (
            [*self.components[:edge], None, *self.components[-edge:]]
            if truncate
            else list(self.components)
        )

        def fmt(val: int | float) -> str:
            if isinstance(val, float):
                return f"{val:g}." if val.is_integer() else f"{val:.4g}"
            return str(val)

        formatted = ["..." if val is None else fmt(val) for val in items]
        return f"[{' '.join(formatted)}]"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Vector):
            return NotImplemented
        return self.components == other.components

    def __add__(self, other: object) -> "Vector":
        if not isinstance(other, Vector):
            return NotImplemented
        if self.dimension != other.dimension:
            raise ValueError(
                f"Dimension mismatch: cannot add {self.dimension}D and {other.dimension}D vectors."
            )
        return Vector([a + b for a, b in zip(self.components, other.components)])

    def __sub__(self, other: object) -> "Vector":
        if not isinstance(other, Vector):
            return NotImplemented
        if self.dimension != other.dimension:
            raise ValueError(
                f"Dimension mismatch: cannot subtract {self.dimension}D and {other.dimension}D vectors."
            )
        return Vector([a - b for a, b in zip(self.components, other.components)])

    def __mul__(self, other: object) -> "Vector":
        """Triggered by `*` for scalar or element-wise (Hadamard) multiplication."""
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.scale(other)
        if not isinstance(other, Vector):
            return NotImplemented
        if self.dimension != other.dimension:
            raise ValueError(
                f"Dimension mismatch: cannot multiply {self.dimension}D and {other.dimension}D vectors."
            )
        return Vector([a * b for a, b in zip(self.components, other.components)])

    def __rmul__(self, other: object) -> "Vector":
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.scale(other)
        return NotImplemented

    def __neg__(self) -> "Vector":
        return Vector([-x for x in self.components])

    def scale(self, factor: int | float) -> "Vector":
        if not self._is_number(factor):
            raise TypeError(f"Scale factor must be a number, got {type(factor).__name__}.")
        return Vector([x * factor for x in self.components])

    def slide(self, s: int | float) -> "Vector":
        if not self._is_number(s):
            raise TypeError(f"Slide offset must be a number, got {type(s).__name__}.")
        return Vector([x + s for x in self.components])

    def dot_product(self, other: "Vector") -> int | float:
        if not isinstance(other, Vector):
            raise TypeError(f"Expected a Vector, got {type(other).__name__}.")
        if self.dimension != other.dimension:
            raise ValueError(
                f"Dimension mismatch: cannot take dot product of {self.dimension}D and {other.dimension}D vectors."
            )
        return sum(a * b for a, b in zip(self.components, other.components))

    def cross_product(self, other: "Vector") -> "Vector":
        """3D cross product (u × v)."""
        if not isinstance(other, Vector):
            raise TypeError(f"Expected a Vector, got {type(other).__name__}.")
        if self.dimension != 3 or other.dimension != 3:
            raise ValueError("Cross product is only defined for 3D vectors.")
        u1, u2, u3 = self.components
        v1, v2, v3 = other.components
        return Vector([
            u2 * v3 - u3 * v2,
            u3 * v1 - u1 * v3,
            u1 * v2 - u2 * v1,
        ])

    def normalize(self) -> "Vector":
        """Returns a unit vector in the same direction."""
        mag = self.magnitude
        if mag == 0:
            raise ValueError("Cannot normalize a zero vector.")
        return Vector([x / mag for x in self.components])

# ==============================================================================
# 2. STREAMLIT SESSION STATE INITIALIZATION
# ==============================================================================

st.set_page_config(page_title="Matrix & Vector Calculator", layout="wide")

if "mem" not in st.session_state:
    st.session_state.mem = Memory()

if "last_result" not in st.session_state:
    st.session_state.last_result = None

mem: Memory = st.session_state.mem

# Re-hydrate stored objects into the current rerun's class definitions so dunder
# operators (+, -, *, @) work seamlessly across Streamlit reruns.
for _k, _v in list(mem.memory.items()):
    if type(_v).__name__ == "Matrix" and not isinstance(_v, Matrix):
        mem.memory[_k] = Matrix(_v.n, _v.m, _v.elements)
    elif type(_v).__name__ == "Vector" and not isinstance(_v, Vector):
        mem.memory[_k] = Vector(_v.components)


# ==============================================================================
# 3. SIDEBAR: MEMORY BANK (VIEW, EDIT, RENAME, DELETE & SNAPSHOTS)
# ==============================================================================

with st.sidebar:
    if st.button("Shut Down App", type="secondary", width = 'stretch'):
        st.warning("Server shut down. You can close this browser tab.")
        os.kill(os.getpid(), signal.SIGTERM)

    st.divider()
    st.header("Memory Bank")

    if not mem.memory:
        st.caption("Memory is empty. Create a matrix or vector to store it here.")
    else:
        for name, obj in list(mem.memory.items()):
            obj_type = type(obj).__name__
            with st.expander(f"**{name}** — {obj_type}", expanded=False):
                # 1. Rename Input
                new_name = st.text_input("Name", value=name, key=f"rename_{name}")

                # 2. Editable Grid for Values
                if obj_type == "Matrix":
                    st.caption(f"Dimensions: {obj.n} × {obj.m}")
                    edited_df = st.data_editor(
                        pd.DataFrame(obj.elements),
                        key=f"edit_grid_{name}",
                        hide_index=True,
                        width = 'stretch',
                    )
                elif obj_type == "Vector":
                    st.caption(f"Dimension: {obj.dimension}D | Magnitude: {obj.magnitude:.4g}")
                    edited_df = st.data_editor(
                        pd.DataFrame([obj.components]),
                        key=f"edit_grid_{name}",
                        hide_index=True,
                        width = 'stretch',
                    )

                # 3. Save Changes & Delete Action Buttons
                btn_save, btn_del = st.columns(2)
                with btn_save:
                    if st.button("Update", key=f"upd_{name}", type="primary", width = 'stretch'):
                        clean_name = new_name.strip()
                        if not clean_name:
                            st.error("Name cannot be empty.")
                        elif clean_name != name and clean_name in mem.memory:
                            st.error(f"'{clean_name}' already exists.")
                        else:
                            if obj_type == "Matrix":
                                obj.elements = edited_df.astype(float).values.tolist()
                            elif obj_type == "Vector":
                                obj.components = edited_df.astype(float).values.flatten().tolist()

                            if clean_name != name:
                                mem.rename(name, clean_name)

                            st.toast(f"Updated '{clean_name}'")
                            st.rerun()

                with btn_del:
                    if st.button("Delete", key=f"del_{name}", width = 'stretch'):
                        mem.delete(name)
                        st.rerun()

        if st.button("Clear All Memory", type="secondary", width = 'stretch'):
            mem.clear()
            st.session_state.last_result = None
            st.rerun()

    st.divider()
    st.subheader("Snapshots")
    snap_name = st.text_input("Snapshot Name", value="Checkpoint_1")

    col_save, col_load = st.columns(2)
    with col_save:
        if st.button("Save", width = 'stretch'):
            mem.save(snap_name)
            st.toast(f"Saved snapshot '{snap_name}'")
    with col_load:
        if st.button("Load", disabled=not mem.deep_memory, width = 'stretch'):
            if mem.load(snap_name):
                st.toast(f"Restored '{snap_name}'")
                st.rerun()
            else:
                st.error("Snapshot not found.")

    if mem.deep_memory:
        st.caption("Saved: " + ", ".join(f"`{k}`" for k in mem.deep_memory))


# ==============================================================================
# 4. MAIN WORKSPACE: DYNAMIC INPUT GRIDS
# ==============================================================================

st.title("Matrix & Vector Calculator")
st.subheader("1. Create & Store")

tab_matrix, tab_vector = st.tabs(["New Matrix", "New Vector"])

with tab_matrix:
    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        n = int(st.number_input("Rows (n)", min_value=1, max_value=10, value=2, step=1))
    with c2:
        m = int(st.number_input("Columns (m)", min_value=1, max_value=10, value=2, step=1))
    with c3:
        mat_name = st.text_input("Matrix Name", value="A")

    empty_mat_df = pd.DataFrame(
        [[0.0 for _ in range(m)] for _ in range(n)],
        columns=[f"Col {j + 1}" for j in range(m)],
    )
    edited_mat_df = st.data_editor(
        empty_mat_df,
        key=f"matrix_editor_{n}_{m}",
        width = 'stretch',
        hide_index=True,
    )

    if st.button("Save Matrix to Memory"):
        if not mat_name.strip():
            st.warning("Please enter a valid name.")
        else:
            elements = edited_mat_df.astype(float).values.tolist()
            mem.store(mat_name.strip(), Matrix(n, m, elements))
            st.toast(f"Saved Matrix '{mat_name}' ({n}x{m})")
            st.rerun()

with tab_vector:
    v1, v2 = st.columns([1, 3])
    with v1:
        dim = int(st.number_input("Dimension", min_value=1, max_value=10, value=3, step=1))
    with v2:
        vec_name = st.text_input("Vector Name", value="v1")

    empty_vec_df = pd.DataFrame(
        [[0.0 for _ in range(dim)]],
        columns=[f"x{i + 1}" for i in range(dim)],
    )
    edited_vec_df = st.data_editor(
        empty_vec_df,
        key=f"vector_editor_{dim}",
        width = 'stretch',
        hide_index=True,
    )

    if st.button("Save Vector to Memory"):
        if not vec_name.strip():
            st.warning("Please enter a valid name.")
        else:
            components = edited_vec_df.astype(float).values.flatten().tolist()
            mem.store(vec_name.strip(), Vector(components))
            st.toast(f"Saved Vector '{vec_name}' ({dim}D)")
            st.rerun()


# ==============================================================================
# 5. CALCULATOR PANEL
# ==============================================================================

st.divider()
st.subheader("2. Calculate")

saved_matrices = {k: v for k, v in mem.memory.items() if type(v).__name__ == "Matrix"}
saved_vectors = {k: v for k, v in mem.memory.items() if type(v).__name__ == "Vector"}

calc_mode = st.radio("Mode", ["Matrix Operations", "Vector Operations"], horizontal=True)

if calc_mode == "Matrix Operations":
    if not saved_matrices:
        st.info("Create and save at least one matrix above to use the calculator.")
    else:
        mat_ops = [
            "Add (+)",
            "Matrix Multiply (@)",
            "Element-wise Multiplication (*)",
            "Dot Product",
            "Scale (* scalar)",
            "Slide (+ scalar)",
            "Transpose (T)",
        ]
        binary_mat_ops = {"Add (+)", "Matrix Multiply (@)", "Element-wise Multiply (*)", "Dot Product"}
        scalar_mat_ops = {"Scale (* scalar)", "Slide (+ scalar)"}

        col1, col2, col3 = st.columns([2, 2, 2])
        with col1:
            name_a = st.selectbox("First Matrix", options=list(saved_matrices.keys()), key="mat_a")
        with col2:
            op = st.selectbox("Operation", mat_ops, key="mat_op")
        with col3:
            name_b = None
            mat_scalar = 1.0
            if op in binary_mat_ops:
                name_b = st.selectbox("Second Matrix", options=list(saved_matrices.keys()), key="mat_b")
            elif op in scalar_mat_ops:
                mat_scalar = st.number_input("Scalar Value", value=2.0, step=1.0, key="mat_scalar")

        p1, p2 = st.columns(2)
        with p1:
            st.caption(f"**{name_a}** ({saved_matrices[name_a].n}×{saved_matrices[name_a].m})")
            st.dataframe(pd.DataFrame(saved_matrices[name_a].elements), hide_index=True)
        if op in binary_mat_ops and name_b:
            with p2:
                st.caption(f"**{name_b}** ({saved_matrices[name_b].n}×{saved_matrices[name_b].m})")
                st.dataframe(pd.DataFrame(saved_matrices[name_b].elements), hide_index=True)

        if st.button("Calculate Matrix", type="primary"):
            try:
                mat_a = saved_matrices[name_a]
                if op == "Add (+)":
                    st.session_state.last_result = mat_a + saved_matrices[name_b]
                elif op == "Matrix Multiply (@)":
                    st.session_state.last_result = mat_a @ saved_matrices[name_b]
                elif op == "Element-wise Multiply (*)":
                    st.session_state.last_result = mat_a * saved_matrices[name_b]
                elif op == "Dot Product":
                    st.session_state.last_result = mat_a.dot_product(saved_matrices[name_b])
                elif op == "Scale (* scalar)":
                    st.session_state.last_result = mat_a.scale(mat_scalar)
                elif op == "Slide (+ scalar)":
                    st.session_state.last_result = mat_a.slide(mat_scalar)
                elif op == "Transpose (T)":
                    st.session_state.last_result = mat_a.transpose
            except (ValueError, TypeError) as e:
                st.error(f"Math Error: {e}")
                st.session_state.last_result = None

else:
    if not saved_vectors:
        st.info("Create and save at least one vector above to use the calculator.")
    else:
        vec_ops = [
            "Add (+)",
            "Subtract (-)",
            "Element-wise Multiply (*)",
            "Dot Product",
            "Cross Product (3D)",
            "Scale (* scalar)",
            "Slide (+ scalar)",
            "Normalize",
            "Magnitude",
        ]
        binary_vec_ops = {
            "Add (+)",
            "Subtract (-)",
            "Element-wise Multiply (*)",
            "Dot Product",
            "Cross Product (3D)",
        }
        scalar_vec_ops = {"Scale (* scalar)", "Slide (+ scalar)"}

        col1, col2, col3 = st.columns([2, 2, 2])
        with col1:
            vec_a = st.selectbox("First Vector", options=list(saved_vectors.keys()), key="vec_a")
        with col2:
            v_op = st.selectbox("Operation", vec_ops, key="vec_op")
        with col3:
            vec_b = None
            vec_scalar = 1.0
            if v_op in binary_vec_ops:
                vec_b = st.selectbox("Second Vector", options=list(saved_vectors.keys()), key="vec_b")
            elif v_op in scalar_vec_ops:
                vec_scalar = st.number_input("Scalar Value", value=2.0, step=1.0, key="vec_scalar")

        p1, p2 = st.columns(2)
        with p1:
            st.caption(f"**{vec_a}** ({saved_vectors[vec_a].dimension}D)")
            st.dataframe(pd.DataFrame([saved_vectors[vec_a].components]), hide_index=True)
        if v_op in binary_vec_ops and vec_b:
            with p2:
                st.caption(f"**{vec_b}** ({saved_vectors[vec_b].dimension}D)")
                st.dataframe(pd.DataFrame([saved_vectors[vec_b].components]), hide_index=True)

        if st.button("Calculate Vector", type="primary"):
            try:
                va = saved_vectors[vec_a]
                if v_op == "Add (+)":
                    st.session_state.last_result = va + saved_vectors[vec_b]
                elif v_op == "Subtract (-)":
                    st.session_state.last_result = va - saved_vectors[vec_b]
                elif v_op == "Element-wise Multiply (*)":
                    st.session_state.last_result = va * saved_vectors[vec_b]
                elif v_op == "Dot Product":
                    st.session_state.last_result = va.dot_product(saved_vectors[vec_b])
                elif v_op == "Cross Product (3D)":
                    st.session_state.last_result = va.cross_product(saved_vectors[vec_b])
                elif v_op == "Scale (* scalar)":
                    st.session_state.last_result = va.scale(vec_scalar)
                elif v_op == "Slide (+ scalar)":
                    st.session_state.last_result = va.slide(vec_scalar)
                elif v_op == "Normalize":
                    st.session_state.last_result = va.normalize()
                elif v_op == "Magnitude":
                    st.session_state.last_result = va.magnitude
            except (ValueError, TypeError) as e:
                st.error(f"Math Error: {e}")
                st.session_state.last_result = None

res = st.session_state.last_result
if res is not None:
    res_type = type(res).__name__
    st.success("Result:")
    if res_type == "Matrix":
        st.dataframe(pd.DataFrame(res.elements), hide_index=True)
        st.code(str(res), language="text")
    elif res_type == "Vector":
        st.dataframe(pd.DataFrame([res.components]), hide_index=True)
        st.code(str(res), language="text")
    elif isinstance(res, (int, float)):
        st.metric(label="Scalar Result", value=f"{res:g}" if isinstance(res, float) else str(res))

    # Only allow saving Matrix or Vector objects back into Memory
    if res_type in {"Matrix", "Vector"}:
        s1, s2 = st.columns([3, 1])
        with s1:
            res_name = st.text_input("Save result as:", value="Result_1")
        with s2:
            st.write("")
            st.write("")
            if st.button("Store Result"):
                if res_name.strip():
                    mem.store(res_name.strip(), res)
                    st.toast(f"Saved '{res_name}' to memory!")
                    st.rerun()