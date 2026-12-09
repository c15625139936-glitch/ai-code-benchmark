"""文件/参数级错误的统一异常类型。"""


class UserInputError(Exception):
    """输入文件或命令行参数不合法。

    对应 spec-v1.1 条 6 的“文件/参数级错误”，由 CLI 层捕获后
    向 stderr 说明原因并以退出码 2 结束。
    """
