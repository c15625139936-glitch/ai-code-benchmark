"""错误类型定义。

按 spec-v1.1 条 6，错误分两层：
- UserInputError: 文件/参数级错误，直接失败，退出码 2。
- 行级脏数据: 在 reader 层被跳过，不计入异常。
"""


class UserInputError(Exception):
    """文件级或参数级错误，最终映射为退出码 2。"""
