from rnaseq_pipeline.rnaseq_utils import detect_common_fastq_name, detect_fallback_fastq_name, detect_layout, \
    SequencingFileType

R1, R2 = SequencingFileType.R1, SequencingFileType.R2
I1 = SequencingFileType.I1

def test_detect_simple_fastq_name():
    assert detect_common_fastq_name('123', ['3543_OF1B_5-2-D6-F3-R1.fq', '3543_OF1B_5-2-D6-F3-R2.fq']) == [R1, R2]

def test_detect_name_with_lowercase():
    assert detect_common_fastq_name('SRR27810032', ['HLA00801R-I19.r1.fq.gz', 'HLA00801R-I19.r2.fq.gz']) == [R1, R2]

def test_sample_name_containing_i2_is_not_an_index_read():
    # SRR3994142 from GSE85107, cell line OCI-AML2
    assert detect_layout('SRR3994142', ['OCI2_DMSO_1.fastq.gz'], is_single_end=True) == [R1]

def test_fallback_still_detects_delimited_index_read():
    assert detect_fallback_fastq_name('123', ['sample_I1.txt', 'sample_R1.txt']) == [I1, R1]
