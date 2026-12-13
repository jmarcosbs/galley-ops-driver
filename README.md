# Galley Ops Driver API

API para despachar impressão de comandas e contas nas impressoras instaladas no Windows.

## Instalador Windows

O instalador fornece uma janela para escolher as filas de **cozinha**, **bar** e **fechamento de conta**, e instala a API como serviço iniciado automaticamente com o Windows. Consulte [windows/README.md](windows/README.md) para gerar o instalador, instalar e testar. As impressoras físicas e seus drivers devem estar instalados no Windows antes da configuração.

## Rodando local
1. Crie/ajuste variáveis de ambiente: `BAR_PRINTER` (bar), `KITCHEN_PRINTER` (cozinha), `BILL_PRINTER` (conta), `BILL_LOGO_PATH` (logo opcional) e `BILL_LOGO_MAX_WIDTH_DOTS` (largura máxima em pontos, padrão 256). O instalador grava as escolhas em `%PROGRAMDATA%\GalleyOpsPrinter\printer-config.json`, que têm prioridade sobre as variáveis de ambiente.
2. Instale deps base: `pip install fastapi uvicorn pydantic djangorestframework python-dotenv pywin32 unidecode Pillow`.
3. Suba o servidor: `uvicorn main:app --host 0.0.0.0 --port 8000`.

## Endpoints
- `GET /health` — verifica se a API esta online.
- `POST /print-bar` — imprime apenas itens do departamento `bar` na impressora do bar.
- `POST /print-kitchen` — imprime apenas itens do departamento `kitchen` na impressora da cozinha.
- `POST /print-bill` — imprime a conta final com itens, servico e total a pagar.
- `POST /print-dashboard-service-fee` — imprime o relatório de serviço.
- `POST /local/test-print/{role}` — página de teste iniciada no próprio PC (`kitchen`, `bar` ou `bill`); rejeita conexões externas.

### Corpo esperado (Order)
```json
{
  "id": 1,
  "date_time": "2024-06-14T18:30:00.000Z",
  "table_number": 12,
  "order_dishes": [
    {
      "dish": {"dish_name": "Suco de Laranja", "department": "bar"},
      "amount": 1,
      "dish_note": "sem acucar"
    },
    {
      "dish": {"dish_name": "Pizza Margherita", "department": "kitchen"},
      "amount": 1,
      "dish_note": null
    }
  ],
  "order_note": "",
  "waiter": "Joao",
  "is_outside": false
}
```

### Corpo esperado (Bill)
```json
{
  "id": 3,
  "date_time": "2024-06-14T20:00:00.000Z",
  "table_number": 8,
  "order_dishes": [
    {
      "dish": {"dish_name": "Cerveja", "department": "bar", "price": 9.5},
      "amount": 2,
      "dish_note": null,
      "unit_price": 9.5
    },
    {
      "dish": {"dish_name": "Hamburguer", "department": "kitchen", "price": 28},
      "amount": 1,
      "dish_note": "bem passado",
      "unit_price": 28
    }
  ],
  "order_note": "",
  "waiter": "Joao",
  "is_outside": false,
  "subtotal": 47,
  "service_fee": 4.7,
  "final_value": 51.7,
  "company_name": "Restaurante Exemplo LTDA",
  "company_address": "Rua das Flores, 123 - Centro - Cidade/UF",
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

## Colecao Postman
- Arquivo: `printer.postman_collection.json` (em `docs/`).
- Configure a variavel `base_url` (default: `http://localhost:8000`).
- Requests incluidos:
  - **Health** (`GET {{base_url}}/health`)
  - **Print Bar** (`POST {{base_url}}/print-bar`) com body de exemplo do Order.
  - **Print Kitchen** (`POST {{base_url}}/print-kitchen`) com body de exemplo do Order.
  - **Print Bill** (`POST {{base_url}}/print-bill`) com body de exemplo do Bill.

Importe o arquivo no Postman (File > Import) e selecione a colecao para testar os endpoints.
