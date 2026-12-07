# Libra — Library Management System

A desktop library-management application built with Python and Tkinter. It provides a dashboard-style interface for managing books, members, circulation, and transaction history.

## Features

- Dashboard overview of library activity
- Add, update, search, sort, and delete book records
- Add, update, search, sort, and delete member records
- Issue, return, and renew books
- Transaction history with status filtering
- Sample-data loader for a quick demonstration
- Automatic overdue-fine calculation

## Library rules configured in the application

| Rule | Default |
|---|---:|
| Standard loan period | 14 days |
| Fine per overdue day | Rs. 2 |
| Maximum active books per member | 3 |
| Maximum renewals per loan | 2 |
| Loan extension per renewal | 7 days |

## Requirements

- Python 3.9 or newer
- Tkinter (normally included with the standard Python installation)

No third-party Python packages are required.

## Run on Windows

1. Install Python from [python.org](https://www.python.org/downloads/). During setup, enable **Add Python to PATH**.
2. Download or clone this repository.
3. Open Command Prompt or PowerShell in the project folder.
4. Run:

```bash
python app.py
```

If `python` is not recognized, try:

```bash
py app.py
```

## Important data note

The current version stores books, members, and issue records in memory while the application is running. **Records reset when the application closes.** Exporting or persistent database storage is not included in this version.

## Project structure

```text
Libra-Library-Management-System/
├── app.py
├── README.md
└── .gitignore
```

## License

No license has been specified. Add a license file if you intend to permit reuse or redistribution.
