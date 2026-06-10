#!/usr/bin/env python3
r"""
按指定次数和间隔切换指定显示器刷新率（Windows）。

示例：
  # 列出显示器
  python refresh_rate_switcher.py --list-displays

  # 列出第 1 个显示器支持的当前分辨率刷新率
  python refresh_rate_switcher.py --display 1 --list-modes

  # 每 10 秒在 60Hz 和 144Hz 之间切换，共切换 6 次
  python refresh_rate_switcher.py --display 1 --rates 60,144 --interval 10 --count 6

  # 指定 Windows 设备名，先测试不真正切换
  python refresh_rate_switcher.py --display \\.\DISPLAY2 --rates 60,165 --interval 5 --count 4 --dry-run
"""

from __future__ import annotations

import argparse
import ctypes
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence


if sys.platform != "win32":
    raise SystemExit("此脚本仅支持 Windows，因为它使用 Windows Display Settings API。")


user32 = ctypes.WinDLL("user32", use_last_error=True)

CCHDEVICENAME = 32
CCHFORMNAME = 32

DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 0x00000001
DISPLAY_DEVICE_MIRRORING_DRIVER = 0x00000008

ENUM_CURRENT_SETTINGS = -1
ENUM_REGISTRY_SETTINGS = -2

DM_PELSWIDTH = 0x00080000
DM_PELSHEIGHT = 0x00100000
DM_BITSPERPEL = 0x00040000
DM_DISPLAYFREQUENCY = 0x00400000

CDS_UPDATEREGISTRY = 0x00000001
CDS_TEST = 0x00000002
CDS_RESET = 0x40000000

DISP_CHANGE_SUCCESSFUL = 0
DISP_CHANGE_RESTART = 1
DISP_CHANGE_FAILED = -1
DISP_CHANGE_BADMODE = -2
DISP_CHANGE_NOTUPDATED = -3
DISP_CHANGE_BADFLAGS = -4
DISP_CHANGE_BADPARAM = -5
DISP_CHANGE_BADDUALVIEW = -6

CHANGE_RESULT_TEXT = {
    DISP_CHANGE_SUCCESSFUL: "成功",
    DISP_CHANGE_RESTART: "成功，但需要重启后生效",
    DISP_CHANGE_FAILED: "切换失败",
    DISP_CHANGE_BADMODE: "显示模式不支持",
    DISP_CHANGE_NOTUPDATED: "无法写入注册表",
    DISP_CHANGE_BADFLAGS: "参数标志无效",
    DISP_CHANGE_BADPARAM: "参数无效",
    DISP_CHANGE_BADDUALVIEW: "DualView 配置不支持该操作",
}


class POINTL(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class _PrinterFields(ctypes.Structure):
    _fields_ = [
        ("dmOrientation", wintypes.SHORT),
        ("dmPaperSize", wintypes.SHORT),
        ("dmPaperLength", wintypes.SHORT),
        ("dmPaperWidth", wintypes.SHORT),
        ("dmScale", wintypes.SHORT),
        ("dmCopies", wintypes.SHORT),
        ("dmDefaultSource", wintypes.SHORT),
        ("dmPrintQuality", wintypes.SHORT),
    ]


class _DisplayFields(ctypes.Structure):
    _fields_ = [
        ("dmPosition", POINTL),
        ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD),
    ]


class _ModeFields(ctypes.Union):
    _anonymous_ = ("printer", "display")
    _fields_ = [("printer", _PrinterFields), ("display", _DisplayFields)]


class DEVMODEW(ctypes.Structure):
    # 结构布局参照 Windows DEVMODEW。打印机字段与显示字段在同一个 union 内，
    # 不能顺序展开，否则 dmBitsPerPel/dmDisplayFrequency 等字段偏移会错误。
    _anonymous_ = ("mode_fields",)
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * CCHDEVICENAME),
        ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("mode_fields", _ModeFields),
        ("dmColor", wintypes.SHORT),
        ("dmDuplex", wintypes.SHORT),
        ("dmYResolution", wintypes.SHORT),
        ("dmTTOption", wintypes.SHORT),
        ("dmCollate", wintypes.SHORT),
        ("dmFormName", wintypes.WCHAR * CCHFORMNAME),
        ("dmLogPixels", wintypes.WORD),
        ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD),
        ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD),
        ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD),
        ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD),
        ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD),
        ("dmPanningHeight", wintypes.DWORD),
    ]


class DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("DeviceName", wintypes.WCHAR * 32),
        ("DeviceString", wintypes.WCHAR * 128),
        ("StateFlags", wintypes.DWORD),
        ("DeviceID", wintypes.WCHAR * 128),
        ("DeviceKey", wintypes.WCHAR * 128),
    ]


EnumDisplayDevicesW = user32.EnumDisplayDevicesW
EnumDisplayDevicesW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DISPLAY_DEVICEW), wintypes.DWORD]
EnumDisplayDevicesW.restype = wintypes.BOOL

EnumDisplaySettingsW = user32.EnumDisplaySettingsW
EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DEVMODEW)]
EnumDisplaySettingsW.restype = wintypes.BOOL

ChangeDisplaySettingsExW = user32.ChangeDisplaySettingsExW
ChangeDisplaySettingsExW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(DEVMODEW), wintypes.HWND, wintypes.DWORD, wintypes.LPVOID]
ChangeDisplaySettingsExW.restype = wintypes.LONG


@dataclass(frozen=True)
class DisplayInfo:
    index: int
    device_name: str
    device_string: str
    state_flags: int
    device_id: str

    @property
    def attached(self) -> bool:
        return bool(self.state_flags & DISPLAY_DEVICE_ATTACHED_TO_DESKTOP)

    @property
    def mirroring(self) -> bool:
        return bool(self.state_flags & DISPLAY_DEVICE_MIRRORING_DRIVER)


@dataclass(frozen=True)
class DisplayMode:
    width: int
    height: int
    bits_per_pel: int
    frequency: int


def make_dev_mode() -> DEVMODEW:
    mode = DEVMODEW()
    mode.dmSize = ctypes.sizeof(DEVMODEW)
    return mode


def enum_displays(include_inactive: bool = False) -> List[DisplayInfo]:
    displays: List[DisplayInfo] = []
    device_index = 0

    while True:
        device = DISPLAY_DEVICEW()
        device.cb = ctypes.sizeof(DISPLAY_DEVICEW)
        if not EnumDisplayDevicesW(None, device_index, ctypes.byref(device), 0):
            break

        info = DisplayInfo(
            index=len(displays) + 1,
            device_name=device.DeviceName,
            device_string=device.DeviceString,
            state_flags=int(device.StateFlags),
            device_id=device.DeviceID,
        )
        if include_inactive or (info.attached and not info.mirroring):
            displays.append(info)

        device_index += 1

    return displays


def resolve_display(display_arg: str) -> DisplayInfo:
    displays = enum_displays(include_inactive=False)
    if not displays:
        raise RuntimeError("没有找到已连接到桌面的显示器。")

    normalized = display_arg.strip()
    if normalized.isdigit():
        index = int(normalized)
        for display in displays:
            if display.index == index:
                return display
        raise ValueError(f"找不到序号为 {index} 的显示器，请先使用 --list-displays 查看。")

    normalized_upper = normalized.upper()
    for display in displays:
        if display.device_name.upper() == normalized_upper:
            return display

    raise ValueError(f"找不到显示器 {display_arg!r}，请先使用 --list-displays 查看。")


def get_current_mode(device_name: str) -> DisplayMode:
    mode = make_dev_mode()
    if not EnumDisplaySettingsW(device_name, ENUM_CURRENT_SETTINGS, ctypes.byref(mode)):
        raise ctypes.WinError(ctypes.get_last_error())
    return DisplayMode(
        width=int(mode.dmPelsWidth),
        height=int(mode.dmPelsHeight),
        bits_per_pel=int(mode.dmBitsPerPel),
        frequency=int(mode.dmDisplayFrequency),
    )


def enum_modes(device_name: str) -> List[DisplayMode]:
    modes = set()
    mode_index = 0

    while True:
        mode = make_dev_mode()
        if not EnumDisplaySettingsW(device_name, mode_index, ctypes.byref(mode)):
            break
        modes.add(
            DisplayMode(
                width=int(mode.dmPelsWidth),
                height=int(mode.dmPelsHeight),
                bits_per_pel=int(mode.dmBitsPerPel),
                frequency=int(mode.dmDisplayFrequency),
            )
        )
        mode_index += 1

    return sorted(modes, key=lambda item: (item.width, item.height, item.bits_per_pel, item.frequency))


def supported_frequencies_for_current_resolution(device_name: str) -> List[int]:
    current = get_current_mode(device_name)
    return sorted(
        {
            mode.frequency
            for mode in enum_modes(device_name)
            if mode.width == current.width
            and mode.height == current.height
            and mode.bits_per_pel == current.bits_per_pel
            and mode.frequency > 1
        }
    )


def parse_rates(value: str) -> List[int]:
    rates: List[int] = []
    for part in value.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            rate = int(part)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"刷新率必须是整数 Hz：{part!r}") from exc
        if rate <= 0:
            raise argparse.ArgumentTypeError("刷新率必须大于 0。")
        rates.append(rate)

    if not rates:
        raise argparse.ArgumentTypeError("至少需要提供一个刷新率，例如 60,144。")
    return rates


def parse_positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"必须是整数：{value!r}") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("必须大于 0。")
    return parsed


def parse_non_negative_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"必须是数字：{value!r}") from exc
    if parsed < 0:
        raise argparse.ArgumentTypeError("不能小于 0。")
    return parsed


def format_mode(mode: DisplayMode) -> str:
    return f"{mode.width}x{mode.height} {mode.bits_per_pel}bit {mode.frequency}Hz"


def result_text(result: int) -> str:
    return CHANGE_RESULT_TEXT.get(result, f"未知结果码 {result}")


def validate_rate(device_name: str, rate: int) -> None:
    current = get_current_mode(device_name)
    mode = make_dev_mode()
    if not EnumDisplaySettingsW(device_name, ENUM_CURRENT_SETTINGS, ctypes.byref(mode)):
        raise ctypes.WinError(ctypes.get_last_error())

    mode.dmPelsWidth = current.width
    mode.dmPelsHeight = current.height
    mode.dmBitsPerPel = current.bits_per_pel
    mode.dmDisplayFrequency = rate
    mode.dmFields = DM_PELSWIDTH | DM_PELSHEIGHT | DM_BITSPERPEL | DM_DISPLAYFREQUENCY

    result = ChangeDisplaySettingsExW(device_name, ctypes.byref(mode), None, CDS_TEST, None)
    if result != DISP_CHANGE_SUCCESSFUL:
        supported = supported_frequencies_for_current_resolution(device_name)
        supported_text = ", ".join(f"{item}Hz" for item in supported) if supported else "未能读取"
        raise RuntimeError(
            f"当前分辨率 {current.width}x{current.height} {current.bits_per_pel}bit 不支持 {rate}Hz："
            f"{result_text(result)}。可尝试刷新率：{supported_text}。"
        )


def set_refresh_rate(device_name: str, rate: int, persist: bool) -> int:
    mode = make_dev_mode()
    if not EnumDisplaySettingsW(device_name, ENUM_CURRENT_SETTINGS, ctypes.byref(mode)):
        raise ctypes.WinError(ctypes.get_last_error())

    mode.dmDisplayFrequency = rate
    mode.dmFields = DM_DISPLAYFREQUENCY

    flags = CDS_UPDATEREGISTRY if persist else 0
    result = ChangeDisplaySettingsExW(device_name, ctypes.byref(mode), None, flags, None)

    # 某些驱动需要 RESET 让更新立即应用；失败时保留原结果，便于排查。
    if result == DISP_CHANGE_SUCCESSFUL and persist:
        reset_result = ChangeDisplaySettingsExW(device_name, None, None, CDS_RESET, None)
        if reset_result != DISP_CHANGE_SUCCESSFUL:
            return reset_result

    return result


def iter_rate_plan(rates: Sequence[int], count: int) -> Iterable[int]:
    for index in range(count):
        yield rates[index % len(rates)]


def list_displays() -> int:
    displays = enum_displays(include_inactive=True)
    if not displays:
        print("未找到显示设备。")
        return 1

    for display in displays:
        state = []
        if display.attached:
            state.append("attached")
        if display.mirroring:
            state.append("mirroring")
        state_text = ", ".join(state) if state else "inactive"
        print(f"{display.index}. {display.device_name}  {display.device_string}  [{state_text}]")
    return 0


def list_modes(display_arg: str) -> int:
    display = resolve_display(display_arg)
    current = get_current_mode(display.device_name)
    modes = enum_modes(display.device_name)

    print(f"显示器：{display.index}. {display.device_name}  {display.device_string}")
    print(f"当前模式：{format_mode(current)}")
    print("支持模式：")
    for mode in modes:
        marker = " *" if mode == current else ""
        print(f"  {format_mode(mode)}{marker}")
    return 0


def run_switch(display_arg: str, rates: Sequence[int], interval: float, count: int, persist: bool, dry_run: bool) -> int:
    display = resolve_display(display_arg)
    original = get_current_mode(display.device_name)

    for rate in sorted(set(rates)):
        validate_rate(display.device_name, rate)

    print(f"显示器：{display.index}. {display.device_name}  {display.device_string}")
    print(f"当前模式：{format_mode(original)}")
    print(f"切换计划：{count} 次，每次间隔 {interval:g} 秒，序列：{', '.join(str(rate) + 'Hz' for rate in rates)}")

    for step, rate in enumerate(iter_rate_plan(rates, count), start=1):
        prefix = f"[{step}/{count}] -> {rate}Hz"
        if dry_run:
            print(f"{prefix}  dry-run，未执行")
        else:
            result = set_refresh_rate(display.device_name, rate, persist=persist)
            print(f"{prefix}  {result_text(result)}")
            if result != DISP_CHANGE_SUCCESSFUL:
                return 2

        if step < count and interval > 0:
            time.sleep(interval)

    final_mode = get_current_mode(display.device_name)
    print(f"完成。当前模式：{format_mode(final_mode)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="按指定次数和间隔切换指定 Windows 显示器刷新率。",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument("--list-displays", action="store_true", help="列出显示器设备。")
    parser.add_argument("--list-modes", action="store_true", help="列出指定显示器支持的显示模式。")
    parser.add_argument("--display", help=r"显示器序号或设备名，例如 1 或 \\.\DISPLAY1。")
    parser.add_argument("--rates", type=parse_rates, help="刷新率序列，逗号分隔，例如 60,144。")
    parser.add_argument("--interval", type=parse_non_negative_float, default=5.0, help="每次切换后的等待秒数，默认 5。")
    parser.add_argument("--count", type=parse_positive_int, default=2, help="总切换次数，默认 2。")
    parser.add_argument("--persist", action="store_true", help="写入系统显示设置；默认只对当前会话生效。")
    parser.add_argument("--dry-run", action="store_true", help="只打印计划并验证模式，不真正切换。")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.list_displays:
            return list_displays()

        if not args.display:
            parser.error("除 --list-displays 外，必须提供 --display。")

        if args.list_modes:
            return list_modes(args.display)

        if not args.rates:
            parser.error("执行切换时必须提供 --rates，例如 --rates 60,144。")

        return run_switch(
            display_arg=args.display,
            rates=args.rates,
            interval=args.interval,
            count=args.count,
            persist=args.persist,
            dry_run=args.dry_run,
        )
    except KeyboardInterrupt:
        print("\n已中断。")
        return 130
    except Exception as exc:  # noqa: BLE001 - 命令行工具需要给出明确错误信息
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
