from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from OncoClaw.sop.sop_loader import SopDocument


@dataclass(frozen=True)
class CapabilitySpec:
    capability_id: str
    step_no: int
    title: str
    dependencies: List[str]
    execution_mode: str
    source_row_indices: List[int]


class CapabilityRegistry:
    def __init__(self) -> None:
        self._items: Dict[str, CapabilitySpec] = {}

    def register(self, spec: CapabilitySpec) -> None:
        self._items[spec.capability_id] = spec

    def resolve(self, capability_id: str) -> CapabilitySpec:
        return self._items[capability_id]

    def list_all(self) -> List[CapabilitySpec]:
        return list(self._items.values())


def compile_capabilities(sop_doc: SopDocument) -> CapabilityRegistry:
    # SOP rows are currently modeled as:
    # 1: Step1 NGS preprocess
    # 2: Step1 ONT preprocess
    # 3: Step2 barcode/UMI assignment
    # 4: Step3 alignment+consensus
    # 5: Step4 clustering
    # 6: Step4 malignant identification
    # 7: Step5 variants
    # 8: Step6 fusion
    # 9: Step7 isoform/splicing
    row_count = len(sop_doc.rows)
    if row_count < 9:
        raise ValueError(
            f"SOP table has {row_count} data rows; expected at least 9 for Step 1-7 mapping."
        )

    specs = [
        CapabilitySpec(
            capability_id="step1_preprocess_qc",
            step_no=1,
            title="Step 1: NGS/ONT preprocessing and QC",
            dependencies=[],
            execution_mode="remote_only",
            source_row_indices=[1, 2],
        ),
        CapabilitySpec(
            capability_id="step2_cb_umi_assignment",
            step_no=2,
            title="Step 2: CB/UMI recognition and assignment",
            dependencies=["step1_preprocess_qc"],
            execution_mode="remote_preferred",
            source_row_indices=[3],
        ),
        CapabilitySpec(
            capability_id="step3_alignment_consensus",
            step_no=3,
            title="Step 3: full-length alignment and consensus",
            dependencies=["step2_cb_umi_assignment"],
            execution_mode="remote_preferred",
            source_row_indices=[4],
        ),
        CapabilitySpec(
            capability_id="step4_tumor_cell_identification",
            step_no=4,
            title="Step 4: clustering and malignant cell identification",
            dependencies=["step1_preprocess_qc"],
            execution_mode="remote_preferred",
            source_row_indices=[5, 6],
        ),
        CapabilitySpec(
            capability_id="step5_somatic_variants",
            step_no=5,
            title="Step 5: somatic variant identification",
            dependencies=["step3_alignment_consensus", "step4_tumor_cell_identification"],
            execution_mode="remote_only",
            source_row_indices=[7],
        ),
        CapabilitySpec(
            capability_id="step6_gene_fusion",
            step_no=6,
            title="Step 6: gene fusion detection",
            dependencies=["step3_alignment_consensus", "step4_tumor_cell_identification"],
            execution_mode="remote_only",
            source_row_indices=[8],
        ),
        CapabilitySpec(
            capability_id="step7_isoform_splicing",
            step_no=7,
            title="Step 7: isoform/splicing analysis",
            dependencies=["step3_alignment_consensus", "step4_tumor_cell_identification"],
            execution_mode="remote_only",
            source_row_indices=[9],
        ),
    ]
    reg = CapabilityRegistry()
    for spec in specs:
        reg.register(spec)
    return reg

