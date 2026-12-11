# Bank Management System

A Python and MySQL command-line banking application supporting staff authentication, customer account management, and real-time balance transactions with tabular console reporting.

## Features

- **Two-Tier Access Control:** Admin verification gate before staff sign-up or login.
- **Account Management:** Open new customer accounts, view account details, update contact information, and close accounts with confirmation prompts.
- **Banking Transactions:** Process deposits and withdrawals with negative/zero input checks and overdraft protection.
- **Formatted Reporting:** Displays individual balances and full account summaries using clean ASCII tables (`PrettyTable`).
- **Auto-Initialized Schema:** Automatically creates the required MySQL database and tables on first run.

## Tech Stack

- **Language:** Python 3.8+
- **Database:** MySQL 8.0+
- **Libraries:** `mysql-connector-python`, `prettytable`, `python-dotenv`

## Prerequisites

- Python 3.8 or higher installed
- MySQL Server running locally or remotely

## Installation & Setup

1. **Clone the repository**
   ```bash
   git clone [https://github.com/Subhan47-Codes/bank-management-system.git](https://github.com/Subhan47-Codes/bank-management-system.git)
   cd bank-management-system
