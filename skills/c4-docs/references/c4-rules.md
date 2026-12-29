# What goes on which level

Read this when it is not clear whether something is a system, a container or a component.

## The system

The system is what the team that owns this repo is responsible for.

| The repo has | System | Everything else |
| --- | --- | --- |
| Several applications of one product | The product | Other teams' services are external systems |
| One service of a bigger product | That service with its own database and topics | Each other service it talks to is an external system, by name |

In the second case do not draw the whole product: this repo cannot prove how the others work.
Ask only if the README and the code do not agree on what the product is.

## Spring Boot to C4

| In the code | In C4 |
| --- | --- |
| Module with `@SpringBootApplication` | Container |
| Library module (`common`, `api-model`) | Nothing. Mention it in a table row of the containers that use it |
| Database, schema, Redis, S3 bucket owned by the team | Container, drawn as Database |
| Database owned by another team | External system. Shared tables: draw the arrow and say so, it is the riskiest kind of link |
| Kafka topic, RabbitMQ queue | Topic or Queue, one box each. Not one box called Kafka: that hides who talks to whom |
| `@FeignClient`, `RestClient`, `WebClient`, `RestTemplate` | Arrow to a container or an external system |
| In-house client library | Arrow to the system it calls. Open the class that uses it to see what for |
| `@RestController`, `@KafkaListener` class | Component |
| `@Service`, `@Repository` | Component, or part of one |
| `@Configuration`, DTO, entity, mapper, exception handler, util | Not drawn |
| In-memory cache or data grid inside the application | Not a container. It is one if it runs on its own |
| Zipkin, Prometheus, log collection | Leave out of the context page. On the containers page only if support needs it |
| H2, Testcontainers, `docker-compose` only for local work | Not the real database. Look for a production driver or profile; else mark it `unconfirmed` |

## How many components

Aim for 5 to 12 on a page. A component is a job, not a class. Group classes that change together: ten rule classes are
one "Discount rules" component, six repositories of one database are one "Order storage". The **Main classes** column
lists the real class names, so nobody loses the way back to the code.

## Usual mistakes

- An arrow with "uses". Say what for: "Gets the order total".
- A topic with the arrow from the topic to the consumer. The consumer starts the read.
- Something taken from a config key alone. The key may be old: find the class that uses it.
- Something from an old document that the code no longer has. The code wins; tell the user about the difference.
- A feature that a setting turns off, drawn as if it always runs. Say which setting.
