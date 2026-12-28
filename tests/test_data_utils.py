from scripts.data_utils import load_dataset


def test_mendeley_dataset_loads_both_classes():
    df, source = load_dataset()
    assert source.exists()
    assert {"query", "label"} == set(df.columns)
    assert df["query"].str.len().gt(0).all()
    assert set(df["label"].unique()) == {0, 1}
    assert len(df) > 1000
