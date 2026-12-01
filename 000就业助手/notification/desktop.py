"""桌面通知：优先 Windows Toast，其次 plyer，最后降级为日志。"""
from __future__ import annotations

import platform

from loguru import logger


def notify(title: str, message: str) -> bool:
    """发送桌面通知，返回是否成功。"""
    try:
        if platform.system() == "Windows":
            return _notify_windows(title, message)
        return _notify_plyer(title, message)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"桌面通知失败: {exc}")
        return False


def _notify_windows(title: str, message: str) -> bool:
    """使用 PowerShell 的 BurntToast（可选）或 winrt 发送 Toast。"""
    import subprocess

    # 尝试 winrt（Windows 10+ 原生 Toast，无需额外安装）
    try:
        from winrt.windows.ui.notifications import ToastNotification, ToastNotificationManager
        from winrt.windows.data.xml.dom import XmlDocument

        xml = (
            "<toast><visual><binding template='ToastGeneric'>"
            f"<text>{title}</text><text>{message}</text>"
            "</binding></visual></toast>"
        )
        doc = XmlDocument()
        doc.load_xml(xml)
        notifier = ToastNotificationManager.create_toast_notifier("JobRadar")
        notifier.show(ToastNotification(doc))
        return True
    except ImportError:
        pass

    # 降级：PowerShell 简单通知（气泡）
    ps = (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] "
        "| Out-Null; "
        "$xml = '<toast><visual><binding template=\"ToastGeneric\"><text>%s</text><text>%s</text>"
        "</binding></visual></toast>'; "
        "$doc = New-Object Windows.Data.Xml.Dom.XmlDocument; $doc.LoadXml($xml); "
        "$toast = New-Object Windows.UI.Notifications.ToastNotification($doc); "
        "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('JobRadar').Show($toast)"
    ) % (title, message)
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            check=False,
            capture_output=True,
            timeout=10,
        )
        return True
    except Exception:  # noqa: BLE001
        return False


def _notify_plyer(title: str, message: str) -> bool:
    try:
        from plyer import notification

        notification.notify(title=title, message=message, timeout=5)
        return True
    except ImportError:
        logger.info(f"[通知] {title}: {message}")
        return False
