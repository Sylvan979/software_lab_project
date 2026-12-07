"""模糊测试：向编解码器投放随机 JSON 与畸形标记，要求只抛受控异常。

afl++ 依赖原生插桩，无法直接测试 Python + Tkinter 桌面程序；这里使用
Hypothesis 对持久化入口 ``codec.decode`` 做属性模糊测试，等价地验证
“任意输入都不能让进程以未捕获异常退出”这一安全属性。
"""

from __future__ import annotations

import unittest
from typing import Any

from hypothesis import given, settings, strategies as st

from app.exceptions import StorageError
from app.repository.codec import decode

MARKER_KEYS = st.sampled_from(
    ["__enum__", "__decimal__", "__datetime__", "_type", "order_id"]
)
JSON = st.recursive(
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False)
    | st.text(max_size=16)
    | st.dictionaries(MARKER_KEYS, st.text(max_size=16), max_size=3),
    lambda children: st.lists(children, max_size=3)
    | st.dictionaries(MARKER_KEYS, children, max_size=3),
    max_leaves=10,
)


class CodecFuzzTest(unittest.TestCase):
    @settings(max_examples=300, deadline=None, derandomize=True)
    @given(JSON)
    def test_decode_only_raises_storage_error(self, value: Any) -> None:
        try:
            decode(value, Any)
        except StorageError:
            pass

    def test_malformed_enum_marker_is_controlled(self) -> None:
        """模糊测试找到的最小反例：__enum__ 为 None 时曾抛 AttributeError。"""
        for broken in ({"__enum__": None}, {"__enum__": "NoSuch.X"}):
            with self.assertRaises(StorageError):
                decode(broken, Any)


if __name__ == "__main__":
    unittest.main()
