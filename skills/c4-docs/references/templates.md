# Page templates

Copy the form exactly: `check` reads it line by line, and it is the part of Mermaid that GitHub, GitLab, Bitbucket and
IDE previews all draw the same way. Mermaid's own `C4Context` syntax is experimental and lays out badly, so it is not used.

Replace every `{{…}}`. Leave out rows and boxes that the system does not have.

## The form of a diagram

| Thing | Write |
| --- | --- |
| Box | `id["Name<br/>[Type: technology]<br/>What it does, 3 to 8 words"]:::class` |
| Person | `id(["Name<br/>[Person]<br/>…"]):::person` |
| Database, cache | `id[("Name<br/>[Database: PostgreSQL]<br/>…")]:::store` |
| Topic, queue | `id[["order.created<br/>[Topic: Kafka]<br/>…"]]:::queue` |
| Arrow | `a -->\|"Reads order total<br/>[HTTPS/JSON]"\| b` (without the backslashes; they are only for this table) |
| Boundary | `subgraph id["Name (software system)"]` … `end` |

- Types: `Person`, `Software System`, `External System`, `Container`, `Component`, `Database`, `Topic`, `Queue`.
  Classes: `person`, `system`, `external`, `container`, `component`, `store`, `queue`.
- One box or one arrow on each line. No `;`, no double quotes inside a label, no id called `end`.
- An arrow points from the one that starts the action. A consumer **reads from** a topic: arrow from consumer to topic.
- Keep the `classDef` lines of the template you copy, and drop those that are not used if you like.

## Evidence

The last column of every elements table. One of:

- a relative link to the file and line, from the page's own folder: `[OrderClient](../../src/main/java/…/OrderClient.java#L12)`
- `told by <who>` for what a person said
- `unconfirmed` for a likely thing nobody has confirmed; it also goes under **Open questions** in README.md

---

## README.md

```markdown
# {{System}}: architecture

{{Two or three sentences: what the system does, for whom, and what it depends on most.}}

| Page | Answers | Read it if you are |
| --- | --- | --- |
| [Context](context.md) | Who uses it, and which systems it needs | anyone |
| [Containers](containers.md) | What runs, what stores data, how they talk | a developer, an architect, support |
| [Components: {{app}}](components-{{app}}.md) | What is inside the application | a developer in this repo |
| [Key flows](flows.md) | What happens in an important request | a developer, support |
| [Deployment](deployment.md) | What runs where | support, operations |

A **container** in C4 is something that runs or stores data (an application, a database), not a Docker container.

## Open questions

- {{A question, and who could answer it}}

## Notes from the team

Decisions and background that the code does not show. Written by people; the skill never changes this section.

Checked against commit: {{short hash}}
```

## context.md

````markdown
# Context: {{System}}

{{One or two sentences: the system and its surroundings, without technology.}}

```mermaid
flowchart TB
    clerk(["Order clerk<br/>[Person]<br/>Takes orders by phone"]):::person
    shop["Shop<br/>[Software System]<br/>Takes orders and tracks payment"]:::system
    bank["Bank<br/>[External System]<br/>Tells if a payment arrived"]:::external

    clerk -->|"Creates orders"| shop
    shop -->|"Asks for payment status"| bank

    classDef person fill:#08427b,stroke:#052e56,color:#ffffff
    classDef system fill:#1168bd,stroke:#0b4884,color:#ffffff
    classDef external fill:#6b6b6b,stroke:#4d4d4d,color:#ffffff
```

| Element | Type | Role | Evidence |
| --- | --- | --- | --- |
| Shop | Software System | … | [README](../../README.md) |
| Order clerk | Person | … | told by {{who}} |
| Bank | External System | … | [BankGateway](../../{{path}}#L10) |
````

## containers.md

People and external systems have the same names as on the context page.

````markdown
# Containers: {{System}}

{{One or two sentences: the main applications and how they talk.}}

```mermaid
flowchart TB
    clerk(["Order clerk<br/>[Person]<br/>Takes orders by phone"]):::person
    subgraph shop["Shop (software system)"]
        orders["order-service<br/>[Container: Spring Boot 3.5, Java 21]<br/>Creates and returns orders"]:::container
        payments["payment-service<br/>[Container: Spring Boot 3.5, Java 21]<br/>Works out what is due"]:::container
        ordersdb[("Orders database<br/>[Database: PostgreSQL]<br/>Holds orders")]:::store
        created[["order.created<br/>[Topic: Kafka]<br/>One message for each new order"]]:::queue
    end
    bank["Bank<br/>[External System]<br/>Tells if a payment arrived"]:::external

    clerk -->|"Creates orders<br/>[HTTPS/JSON]"| orders
    orders -->|"Reads and writes orders<br/>[JPA]"| ordersdb
    orders -->|"Announces new orders<br/>[Kafka]"| created
    payments -->|"Learns of new orders<br/>[Kafka]"| created
    payments -->|"Gets the order total<br/>[HTTPS/JSON]"| orders
    payments -->|"Asks for payment status<br/>[HTTPS]"| bank

    classDef person fill:#08427b,stroke:#052e56,color:#ffffff
    classDef container fill:#2a6fb0,stroke:#1d4f80,color:#ffffff
    classDef store fill:#2f6f62,stroke:#1f4d43,color:#ffffff
    classDef queue fill:#7a5195,stroke:#573a6b,color:#ffffff
    classDef external fill:#6b6b6b,stroke:#4d4d4d,color:#ffffff
```

| Element | Type | Responsibility | Technology | Evidence |
| --- | --- | --- | --- | --- |

## How they talk

| From | To | What for | How | If it is down |
| --- | --- | --- | --- | --- |
````

**If it is down** comes from code: a timeout, retry, circuit breaker or fallback. If you see none, write `no handling found`.

## components-<app>.md

One page for each Spring Boot application. Only what touches it from outside is drawn around it.

````markdown
# Components: {{app}}

{{One or two sentences: how a request passes through.}}

```mermaid
flowchart TB
    clerk(["Order clerk<br/>[Person]<br/>Takes orders by phone"]):::person
    subgraph app["order-service (container)"]
        api["Order API<br/>[Component: REST controller]<br/>Checks input, returns orders"]:::component
        logic["Order logic<br/>[Component: Spring service]<br/>Sets the total and the status"]:::component
        store["Order storage<br/>[Component: Spring Data repository]<br/>Loads and saves orders"]:::component
        events["Order events<br/>[Component: Kafka producer]<br/>Sends order.created"]:::component
    end
    ordersdb[("Orders database<br/>[Database: PostgreSQL]<br/>Holds orders")]:::store
    created[["order.created<br/>[Topic: Kafka]<br/>One message for each new order"]]:::queue

    clerk -->|"Creates orders<br/>[HTTPS/JSON]"| api
    api -->|"Passes valid requests"| logic
    logic -->|"Saves the order"| store
    logic -->|"Announces the order"| events
    store -->|"Reads and writes<br/>[SQL]"| ordersdb
    events -->|"Publishes<br/>[Kafka]"| created

    classDef person fill:#08427b,stroke:#052e56,color:#ffffff
    classDef component fill:#85bbf0,stroke:#5d82a8,color:#000000
    classDef store fill:#2f6f62,stroke:#1f4d43,color:#ffffff
    classDef queue fill:#7a5195,stroke:#573a6b,color:#ffffff
```

| Element | Type | Responsibility | Main classes | Evidence |
| --- | --- | --- | --- | --- |

## API

| Endpoint | Does | Errors | Handled by |
| --- | --- | --- | --- |
````

Rows for the database, topic, person and so on are needed here too; their evidence can link to `containers.md`.

## flows.md

````markdown
# Key flows

## {{Create an order}}

{{One sentence: what starts it and what is true at the end.}} Starts at [OrderController](../../{{path}}#L23).

```mermaid
sequenceDiagram
    participant clerk as Order clerk
    participant orders as order-service
    participant db as Orders database
    participant topic as order.created
    clerk->>orders: POST /orders
    alt input is not valid
        orders-->>clerk: 400 with the wrong fields
    else input is valid
        orders->>db: save the order
        orders->>topic: order id and total
        orders-->>clerk: 201 with the order
    end
```

**Worth knowing:** {{what the code does that a reader would not expect: no retry, sent before the commit, turned off by a setting.}}
````

Participants have the names from the other pages. No `;` or `#` in a message.

## deployment.md

One diagram for each environment that differs. Subgraphs are where things run; boxes are the containers from `containers.md`.

````markdown
# Deployment

```mermaid
flowchart TB
    subgraph cluster["Kubernetes cluster, production"]
        subgraph ns["Namespace shop"]
            orders["order-service<br/>[Container: Docker image]<br/>3 replicas"]:::container
        end
    end
    subgraph rds["AWS RDS"]
        ordersdb[("Orders database<br/>[Database: PostgreSQL 15]<br/>Managed")]:::store
    end

    orders -->|"Reads and writes orders<br/>[JDBC, 5432]"| ordersdb

    classDef container fill:#2a6fb0,stroke:#1d4f80,color:#ffffff
    classDef store fill:#2f6f62,stroke:#1f4d43,color:#ffffff
```

| Where | What runs there | Set in |
| --- | --- | --- |

## Settings that differ between environments

| Setting | What it changes | Set in |
| --- | --- | --- |
````

Names of settings only, never values of secrets.
