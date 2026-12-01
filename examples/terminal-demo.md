# Synthetic terminal demo

Use a separate demo database. All figures are invented.
From the repository root, set the path in this PowerShell session before starting.

```powershell
$env:SPENDING_TRACKER_DATABASE = Join-Path (Get-Location) "data/demo.db"
```

Choose a new filename if that demo database already contains records.

1. Run python -m spending_tracker.
2. Add income of 1200 dated 2026-11-01 in Student finance.
3. Add an expense of 850 dated 2026-11-02 in Accommodation with note November rent.
4. Set an overall budget of 1000 for 2026-11.
5. Set an Accommodation budget of 800 for the same month.
6. View the report for 2026-11.

Expected income is £1,200.00, expenses £850.00, and net cash flow £350.00.
Overall remaining is £150.00. Accommodation is overspent by £50.00.

7. Filter transactions by month 2026-11 and type expense.
8. Edit rent to 840, keep the date and category, and use /clear for the note.
9. Export 2026-11 to exports/demo.csv and inspect the header and two rows.
10. Try deleting Accommodation. Its transaction and budget block deletion.
11. Remove the category budget, delete the rent transaction, then delete the category.
12. Restart. The category stays absent, and the income persists.

After closing the demo, restore the default database selection for this shell.

```powershell
Remove-Item Env:SPENDING_TRACKER_DATABASE
```
