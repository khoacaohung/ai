"""
Safe print utility to handle Unicode encoding errors on Windows console.
This module provides a safe_print function that automatically falls back
to ASCII-safe printing if the console doesn't support UTF-8/emoji.
"""

import sys

def safe_print(*args, **kwargs):
    """
    Print với xử lý lỗi encoding.
    Tự động fallback sang ASCII nếu console không hỗ trợ UTF-8/emoji.
    
    Args:
        *args: Arguments to print
        **kwargs: Keyword arguments for print()
    """
    try:
        print(*args, **kwargs)
    except (UnicodeEncodeError, UnicodeDecodeError):
        # Fallback: remove emojis and special characters
        safe_args = []
        for arg in args:
            if isinstance(arg, str):
                # Remove emoji and special unicode characters
                safe_str = arg.encode('ascii', errors='ignore').decode('ascii')
                safe_args.append(safe_str)
            else:
                safe_args.append(arg)
        print(*safe_args, **kwargs)

