import pytest


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(items):
    target = "test_make_numbered_dir_multiprocess_safe"

    selected = [
        item for item in items
        if item.name == target
    ]

    if len(selected) != 1:
        return

    original = selected[0]

    for i in range(1, 4):
        clone = original.from_parent(
            original.parent,
            name=f"{original.name}_parallel_{i}",
            originalname=original.originalname or original.name,
        )
        items.append(clone)