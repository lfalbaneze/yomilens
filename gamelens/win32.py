"""Chamadas Win32: somente janelas próprias, metadados públicos e atalhos."""
import ctypes
from ctypes import wintypes
import os

if os.name == 'nt':
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.SetWindowDisplayAffinity.restype = wintypes.BOOL
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]


def enable_dpi():
    if os.name != 'nt':
        raise RuntimeError('GameLens requer Windows 10 2004+ / Windows 11, x64.')
    user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


def exclude(hwnd):
    if not user32.SetWindowDisplayAffinity(int(hwnd), 0x11):
        raise OSError(ctypes.get_last_error(), 'Não foi possível excluir uma janela da captura.')


def position(hwnd, rect, topmost=True):
    if not user32.SetWindowPos(int(hwnd), wintypes.HWND(-1 if topmost else -2), round(rect.x), round(rect.y), round(rect.w), round(rect.h), 0x10 | 0x40):
        raise ctypes.WinError(ctypes.get_last_error())


def title(hwnd):
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def game_active(expected):
    if not expected:
        return True
    hwnd = user32.GetForegroundWindow()
    return bool(hwnd and not user32.IsIconic(hwnd) and title(hwnd) == expected)


def windows():
    result = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def callback(hwnd, _):
        text = title(hwnd)
        if text and user32.IsWindowVisible(hwnd) and not text.startswith('GameLens'):
            result.append(text)
        return True
    user32.EnumWindows(callback_type(callback), 0)
    return sorted(set(result))


def parse_hotkey(value):
    parts = value.upper().split('+')
    modifiers = {'ALT': 1, 'CTRL': 2, 'SHIFT': 4, 'WIN': 8}
    mods = 0x4000  # MOD_NOREPEAT
    for p in parts[:-1]:
        if p not in modifiers:
            raise ValueError(f'Atalho inválido: {value}')
        mods |= modifiers[p]
    key = parts[-1]
    if key.startswith('F') and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x70 + int(key[1:]) - 1
    elif len(key) == 1 and key.isascii() and key.isalnum():
        vk = ord(key)
    else:
        raise ValueError('Use uma letra, número ou F1–F24 com modificadores.')
    if len(parts) < 2:
        raise ValueError('Use pelo menos um modificador no atalho global.')
    return mods, vk


class Hotkeys:
    def __init__(self, hwnd):
        self.hwnd, self.registered = int(hwnd), []

    def close(self):
        for identifier in self.registered:
            user32.UnregisterHotKey(self.hwnd, identifier)
        self.registered.clear()

    def register(self, keys):
        parsed = [parse_hotkey(k) for k in keys]
        if len(set(parsed)) != len(parsed):
            raise ValueError('Atalhos duplicados.')
        self.close()
        for identifier, (mods, vk) in enumerate(parsed, 1):
            if not user32.RegisterHotKey(self.hwnd, identifier, mods, vk):
                self.close()
                raise RuntimeError(f'Conflito ao registrar {keys[identifier-1]}. Escolha outro atalho.')
            self.registered.append(identifier)
