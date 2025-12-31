#!/bin/bash
# Script to add .dark class support to all dark mode CSS selectors

cd "/home/itcaohung/AI NEW"

# Backup files
cp public/elements/TaskGrid.jsx public/elements/TaskGrid.jsx.backup
cp public/login.css public/login.css.backup
cp public/dark-mode.css public/dark-mode.css.backup

# Add .dark class to TaskGrid.jsx dark mode selectors
# This will duplicate each selector: body[data-theme="dark"] -> body[data-theme="dark"], body.dark
sed -i 's/body\[data-theme="dark"\] \(\.tg-[^ ]*\)/body[data-theme="dark"] \1,\n      body.dark \1/g' public/elements/TaskGrid.jsx

# Add .dark class to login.css dark mode selectors  
sed -i 's/body\[data-theme="dark"\] \([^ {]*\)/body[data-theme="dark"] \1,\nbody.dark \1/g' public/login.css

# Add .dark class to dark-mode.css selectors
sed -i 's/body\[data-theme="dark"\] \([^ {]*\)/body[data-theme="dark"] \1,\nbody.dark \1/g' public/dark-mode.css

echo "✅ Added .dark class support to all CSS files"
echo "Files modified:"
echo "- public/elements/TaskGrid.jsx"
echo "- public/login.css"
echo "- public/dark-mode.css"
echo ""
echo "Backups created with .backup extension"
