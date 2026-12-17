# Rx UI

The everyday RxPharm actions as a fast single-page app at **/rx** (Vue 3 + frappe-ui),
on the same ERPNext site. Desk stays for everything else.

Each action is one screen in `frontend/src/pages/` and one module in `rx_ui/api/` that
does the work on the server with ERPNext's own functions, so the screens stay thin and
ERPNext's rules (permissions, validation, hooks of the other apps) still apply.

| Action | Screen | API |
|---|---|---|
| Receive a delivery | `/rx/receive` | `rx_ui.api.receive` |

## Build

    cd frontend && npm install && npm run build      # -> rx_ui/public/frontend, rx_ui/www/rx.html

Dev server with the bench behind it (proxies /api, /assets to the site):

    cd frontend && npm run dev      # http://localhost:8080/rx

Install on a bench: `bench get-app <repo>`, `bench --site <site> install-app rx_ui`.
