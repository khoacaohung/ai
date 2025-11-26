"""
Site customization for UTF-8 encoding
Automatically configures Python to use UTF-8 for console I/O on Windows
Place this file in your project root to enable UTF-8 console output
"""

import sys
import os

# Force UTF-8 encoding for stdout/stderr on Windows
if sys.platform == 'win32':
    try:
        import io
        # Wrap stdout and stderr with UTF-8 encoding
        if hasattr(sys.stdout, 'buffer'):
            sys.stdout = io.TextIOWrapper(
                sys.stdout.buffer, 
                encoding='utf-8', 
                errors='replace',
                line_buffering=True
            )
        if hasattr(sys.stderr, 'buffer'):
            sys.stderr = io.TextIOWrapper(
                sys.stderr.buffer, 
                encoding='utf-8', 
                errors='replace',
                line_buffering=True
            )
        
        # Set environment variable for subprocesses
        os.environ['PYTHONIOENCODING'] = 'utf-8'
        
    except Exception as e:
        # If wrapping fails, continue without it
        print(f"Warning: Could not set UTF-8 encoding: {e}", file=sys.__stderr__)
