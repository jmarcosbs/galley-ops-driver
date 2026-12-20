# Galley Ops Driver API

API for printing order tickets and bills on printers installed in Windows.

## Windows installer

The installer provides a desktop window to select **kitchen**, **bar**, and **bill** printer queues and installs the API as a service that starts automatically with Windows. See [windows/README.md](windows/README.md) for build, installation, and testing instructions. Install the physical printers and their Windows drivers before configuring the app.

The desktop window includes a **Ver logs** (View logs) button. Select service output, service errors, or service manager logs; the viewer refreshes every second and shows up to 500 lines within the last 128 KiB of each file. You can pause automatic refresh to inspect messages. Logs are read locally from the installation directory and are never modified by the viewer.

## Running locally
1. Configure environment variables: `BAR_PRINTER` (bar), `KITCHEN_PRINTER` (kitchen), `BILL_PRINTER` (bill), `BILL_LOGO_PATH` (optional manual logo), and `BILL_LOGO_MAX_WIDTH_DOTS` (maximum width in dots, default 256). The installer saves printer choices in `%PROGRAMDATA%\GalleyOpsPrinter\printer-config.json`; these take precedence over environment variables. The desktop app can also save a bill logo to `%PROGRAMDATA%\GalleyOpsPrinter\bill-logo.png`, which takes precedence over `BILL_LOGO_PATH`.
2. Install the base dependencies: `pip install fastapi uvicorn pydantic djangorestframework python-dotenv pywin32 unidecode Pillow`.
3. Start the server: `uvicorn main:app --host 0.0.0.0 --port 8000`.

## Endpoints
- `GET /health` — checks whether the API is online.
- `POST /print-bar` — prints only `bar` department items on the bar printer.
- `POST /print-kitchen` — prints only `kitchen` department items on the kitchen printer.
- `POST /print-bill` — prints the final bill with items, service fee, and total due.
- `POST /print-dashboard-service-fee` — prints the service fee report.
- `POST /local/test-print/{role}` — prints a test page requested from the same PC (`kitchen`, `bar`, or `bill`); rejects external connections.

### Expected payload (Order)
```json
{
  "id": 1,
  "date_time": "2024-06-14T18:30:00.000Z",
  "table_number": 12,
  "order_dishes": [
    {
      "dish": {"dish_name": "Orange Juice", "department": "bar"},
      "amount": 1,
      "dish_note": "no sugar"
    },
    {
      "dish": {"dish_name": "Margherita Pizza", "department": "kitchen"},
      "amount": 1,
      "dish_note": null
    }
  ],
  "order_note": "",
  "waiter": "Alex",
  "is_outside": false
}
```

### Expected payload (Bill)
```json
{
  "id": 3,
  "date_time": "2024-06-14T20:00:00.000Z",
  "table_number": 8,
  "order_dishes": [
    {
      "dish": {"dish_name": "Beer", "department": "bar", "price": 9.5},
      "amount": 2,
      "dish_note": null,
      "unit_price": 9.5
    },
    {
      "dish": {"dish_name": "Burger", "department": "kitchen", "price": 28},
      "amount": 1,
      "dish_note": "well done",
      "unit_price": 28
    }
  ],
  "order_note": "",
  "waiter": "Alex",
  "is_outside": false,
  "subtotal": 47,
  "service_fee": 4.7,
  "final_value": 51.7,
  "company_name": "Example Restaurant Ltd.",
  "company_address": "123 Example Street - Downtown - City/State",
  "company_cnpj": "00.000.000/0001-00",
  "company_ie": "123456789",
  "access_key": "00000000000000000000000000000000000000000000",
  "access_key_url": "https://sat.ef.sc.gov.br/nfce/consulta",
  "qr_url": "https://sat.ef.sc.gov.br/nfce/consulta",
  "nfce_number": "118",
  "nfce_series": "1",
  "emission_datetime": "2024-06-14T20:00:00-03:00",
  "authorization_protocol": "242251682270691",
  "authorization_datetime": "2024-06-14T20:00:00-03:00"
}
```

## Postman collection
- File: `printer.postman_collection.json` (in `docs/`).
- Set the `base_url` variable (default: `http://localhost:8000`).
- Included requests:
  - **Health** (`GET {{base_url}}/health`)
  - **Print Bar** (`POST {{base_url}}/print-bar`) with a sample Order payload.
  - **Print Kitchen** (`POST {{base_url}}/print-kitchen`) with a sample Order payload.
  - **Print Bill** (`POST {{base_url}}/print-bill`) with a sample Bill payload.

Import the file into Postman (File > Import) and select the collection to test the endpoints.

## Persistent print queue

The Windows agent stores its queue in `print-queue.sqlite3` beside
`printer-config.json` (normally under `%ProgramData%\GalleyOpsPrinter`).
Bar, kitchen, bills and reports share the queue. Jobs targeting the same
Windows printer run sequentially; different printers can run in parallel.

The print endpoints return HTTP 202 after the job is stored. Send an
`Idempotency-Key` header to make retries safe. Reusing a key with a different
payload returns 409. Older clients without a key still work, but their retries
cannot be deduplicated.

Open **Fila de impressão** in the desktop configuration app to inspect jobs.
`submitted` means the print function returned after submitting to the spooler.
`uncertain` means the agent cannot establish the outcome and will not
automatically resend. Inspect the Windows spooler and paper before confirming
a manual reprint. A manual reprint creates a new job.

The database contains print payloads, including bill data. Keep the directory
restricted to the service and authorized operators. Jobs are retained for
deduplication; plan periodic archival before removing old records.

Deploy the updated Windows agent first, then the backend. The backend uses
`PRINT_JOB_NAMESPACE` when set, otherwise `SERVICE_DOMAIN`, as the prefix
for job keys. Keep that namespace stable and unique per environment.
