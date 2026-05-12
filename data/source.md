# The Twelve-Factor App

## Introduction

The twelve-factor app is a methodology for building software-as-a-service applications that:

- Use declarative formats for setup automation, to minimize time and cost for new developers
- Maintain clean contracts with operating systems for maximum portability
- Deploy effectively on modern cloud platforms
- Minimize gaps between development and production environments
- Scale without requiring major architectural changes

The methodology applies to apps in any programming language using various backing services. This document synthesizes experience from hundreds of app developments and deployments through the Heroku platform. It addresses systemic problems in modern application development and provides a shared vocabulary for discussing those problems.

---

## I. Codebase — One codebase tracked in revision control, many deploys

### Core Concept

The fundamental principle states: "One codebase tracked in revision control, many deploys."

### Version Control Requirement

Applications must be tracked in version control systems like Git, Mercurial, or Subversion. A "codebase" is defined as either a single repository or multiple repositories sharing a common root commit.

### One-to-One Relationship

There is a strict correlation between codebases and applications:
- Multiple codebases indicate a distributed system, not a single app
- Shared code across apps violates twelve-factor principles; instead, factor shared code into libraries which can be included through the dependency manager

### Multiple Deploys, Single Codebase

While one codebase exists per app, it deploys across many environments — production, staging, and local development. Different versions may be active across these deploys, but they maintain the same underlying codebase, making them identifiable as different instances of the same application.

---

## II. Dependencies — Explicitly declare and isolate dependencies

### Core Principle

"A twelve-factor app never relies on implicit existence of system-wide packages." Instead, applications must explicitly declare all dependencies through a manifest and use isolation tools during execution.

### Dependency Declaration and Isolation Together

The methodology requires both components working in tandem. Declaration alone (listing what's needed) or isolation alone (keeping things separate) is insufficient — both must be implemented.

### Language-Specific Examples

- Ruby: Bundler uses `Gemfile` for declaration and `bundle exec` for isolation
- Python: Pip handles declaration while Virtualenv provides isolation
- C: Autoconf declares dependencies; static linking provides isolation

### Developer Onboarding Benefits

Explicit dependency management streamlines setup for new team members. A developer only needs the language runtime and dependency manager pre-installed, then can execute a single build command (like `bundle install` or `lein deps`) to establish all requirements deterministically.

### System Tools and Vendoring

Applications shouldn't assume system-wide tools like ImageMagick or curl exist. Since availability and version compatibility cannot be guaranteed across deployment environments, necessary system tools should be bundled directly into the application.

---

## III. Config — Store config in the environment

### Overview

The third principle emphasizes storing configuration in environment variables rather than embedding it in code.

### Configuration Definition

The document defines config as "everything that is likely to vary between deploys" including database credentials, external service keys, and deployment-specific values.

### Core Requirement

"The twelve-factor app stores config in environment variables" rather than hardcoded constants or scattered config files. This approach ensures code can be open-sourced without compromising credentials.

### Why Environment Variables?

The methodology advocates for env vars because they:
- Allow changes between deployments without code modification
- Cannot be accidentally committed to version control
- Work across programming languages and operating systems
- Function as granular, independent controls

### What Config Excludes

Internal application configuration (like routing files or module connections) that remains consistent across deployments is not considered "config" under this framework and should remain in code.

### Against Grouped Environments

The twelve-factor approach rejects grouping variables into named "environments" (development, staging, production), as this creates management problems when scaled. Instead, each deployment manages its own independent environment variables.

---

## IV. Backing Services — Treat backing services as attached resources

### Definition of Backing Services

Backing services are defined as "any service the app consumes over the network as part of its normal operation." Examples include databases (MySQL, CouchDB), messaging systems (RabbitMQ, Beanstalkd), email services (Postfix), and caching layers (Memcached).

### Local vs. Third-Party Services

The methodology distinguishes between locally-managed services and third-party offerings. Third-party examples include Postmark (email), New Relic and Loggly (monitoring), Amazon S3 (asset storage), and external APIs like Twitter and Google Maps.

### Core Principle

"The code for a twelve-factor app makes no distinction between local and third party services." Both should be treated as attached resources, configured via URLs or credentials stored in configuration files.

### Practical Flexibility

A key benefit is the ability to swap services without code changes. For instance, replacing a local MySQL database with Amazon RDS or switching local SMTP to Postmark requires only configuration updates.

### Resource Management

Each distinct backing service constitutes a resource. Multiple databases count as separate resources. This loose coupling allows administrators to attach and detach resources dynamically during runtime for maintenance or troubleshooting.

---

## V. Build, Release, Run — Strictly separate build and run stages

### The Three Stages

**Build Stage:** "A transform which converts a code repo into an executable bundle" that fetches dependencies and compiles binaries and assets.

**Release Stage:** Combines the build with deployment configuration to create a release ready for execution.

**Run Stage:** Executes the app in the production environment by launching processes against a selected release.

### Key Principles

The methodology emphasizes that "it is impossible to make changes to the code at runtime, since there is no way to propagate those changes back to the build stage."

Each release requires a unique identifier (timestamp or incrementing number) and operates as an append-only ledger — releases cannot be modified after creation.

### Practical Considerations

The approach recommends keeping the run stage simple, since runtime failures can occur outside business hours without developer support. The build stage can be more complex since developers directly oversee that process. Tools like Capistrano enable easy rollbacks to previous releases.

---

## VI. Processes — Execute the app as one or more stateless processes

### Key Principles

**Core Concept:** "Execute the app as one or more stateless processes"

Applications should operate without storing state locally. Instead, "Any data that needs to persist must be stored in a stateful backing service, typically a database."

### Important Guidelines

The methodology allows temporary, single-transaction use of memory or filesystem as a cache (such as processing a downloaded file), but warns that "a twelve-factor app never assumes that anything cached in memory or on disk will be available on a future request."

Process restarts from code deployments or environment changes typically erase all local state, so developers should design accordingly.

### Specific Anti-Patterns to Avoid

The document cautions against relying on "sticky sessions" — caching user session data within a process and routing related requests to the same instance. This violates the stateless principle.

For session management, the guidance recommends using "a datastore that offers time-expiration, such as Memcached or Redis."

### Asset Compilation

Rather than using the filesystem to cache compiled assets, applications should perform asset compilation during the build stage using tools like the Rails asset pipeline.

---

## VII. Port Binding — Export services via port binding

### Core Principle

"The twelve-factor app is completely self-contained" and operates by exporting HTTP services through port binding rather than relying on embedded webserver containers.

### Self-Contained Architecture

Applications should not depend on runtime webserver injection. Instead, they independently bind to a port and listen for incoming requests.

### Implementation Approach

Developers incorporate webserver libraries directly into their application code using dependency declaration tools. Examples include Tornado (Python), Thin (Ruby), and Jetty (Java).

### Development vs. Production

During local development, services are accessed via URLs like `http://localhost:5000/`. In production environments, a routing layer directs public requests to the port-bound processes.

### Service Flexibility

While HTTP is the primary use case, this approach supports any server software that binds to ports — including XMPP servers and Redis instances.

### Composability

One application can serve as a backing service for another by providing its URL as a configuration resource, enabling modular system architecture.

---

## VIII. Concurrency — Scale out via the process model

### Main Content

Factor VIII focuses on scaling through a process model. The twelve-factor approach treats processes as first-class citizens, drawing from Unix daemon principles. Rather than relying on internal threading or a single large application instance, this methodology advocates distributing work across multiple processes.

The framework distinguishes between different process types — web processes handle HTTP requests while worker processes manage background tasks. This separation enables flexible scaling: "adding more concurrency is a simple and reliable operation."

### Key Architectural Principles

- Applications should span multiple processes across multiple machines for horizontal scaling
- Processes may still use internal multiplexing through threads or async models (EventMachine, Twisted, Node.js)
- The collection of process types and quantities is called the process formation

### Operational Guidelines

Twelve-factor apps should avoid daemonizing or creating PID files. Instead, external process managers (systemd, cloud platforms, Foreman) should handle process lifecycle, logging, crash recovery, and restarts.

This approach emphasizes the share-nothing, horizontally distributable nature of well-designed twelve-factor applications, making scaling predictable and reliable.

---

## IX. Disposability — Maximize robustness with fast startup and graceful shutdown

### Core Principle

"Processes should be started or stopped at a moment's notice" to enable elastic scaling, rapid deployments, and production robustness.

### Key Recommendations

1. **Fast Startup**: Minimize startup time to just a few seconds, enabling agile release processes and easier scaling across physical machines.

2. **Graceful Shutdown**: When receiving a SIGTERM signal, processes should:
   - Stop accepting new requests
   - Allow current requests to complete
   - Then exit cleanly
   - For web processes, this means ceasing to listen on the service port

3. **Worker Process Handling**: Return current jobs to work queues during shutdown. Systems like RabbitMQ (using NACK) and Beanstalkd automatically restore jobs when workers disconnect.

4. **Job Design**: All jobs must be reentrant and idempotent — typically achieved through transactions or idempotent operations — to handle unexpected terminations.

5. **Sudden Failure Resilience**: Applications should withstand abrupt hardware failures through robust queueing backends that restore disconnected jobs.

The section references "crash-only design" as an architectural approach maximizing this resilience principle.

---

## X. Dev/Prod Parity — Keep development, staging, and production as similar as possible

### Key Concepts

The traditional approach creates substantial gaps between development and production in three areas:

- **Time gap**: Code may take weeks or months to reach production
- **Personnel gap**: Different teams write versus deploy code
- **Tools gap**: Development uses different software stacks than production

The twelve-factor approach addresses these by keeping "the gap between development and production small."

### Main Recommendations

Developers should resist using different backing services (databases, caches, queues) locally versus in production. For instance, using SQLite locally while PostgreSQL runs in production creates incompatibilities that undermine continuous deployment.

Modern tools make this practical: package managers like Homebrew and apt-get, along with provisioning tools such as Chef and Puppet combined with Docker and Vagrant, enable developers to run local environments that closely mirror production.

While adapter libraries help abstract backing service differences, the methodology emphasizes that "all deploys of the app (developer environments, staging, production) should be using the same type and version of each of the backing services."

This approach reduces friction and encourages the rapid, continuous deployment that twelve-factor applications are designed to support.

---

## XI. Logs — Treat logs as event streams

### Core Concept

The eleventh factor emphasizes treating logs as event streams rather than files. According to the methodology, "Treat logs as event streams" and applications should not manage logfile storage themselves.

### Key Principles

**Output Handling**: A twelve-factor app should "write its event stream, unbuffered, to stdout" rather than managing its own log files. During development, developers observe this stream directly in their terminal.

**Environment Management**: In production or staging environments, the execution platform captures and routes all process streams to designated destinations. The application has no visibility into or control over where logs are ultimately stored or archived.

**Processing Capabilities**: Once captured, log streams can be directed to various analytical systems including Splunk for indexing and analysis, or Hadoop/Hive for data warehousing. These tools enable organizations to:

- Search historical events
- Track trends through large-scale graphing
- Set up automated alerts based on custom thresholds

### Tools

Open-source solutions like Logplex and Fluentd serve as examples of log routing infrastructure that handle stream management outside the application.

This approach decouples application concerns from infrastructure operations, allowing the execution environment complete responsibility for log persistence and analysis.

---

## XII. Admin Processes — Run admin/management tasks as one-off processes

### Core Principle

"Run admin/management tasks as one-off processes"

Beyond regular application processes (like web request handlers), developers need to execute occasional administrative tasks such as:

- Database migrations (e.g., `manage.py migrate` for Django)
- Interactive console/REPL sessions for code inspection
- One-time scripts stored in the repository

### Main Recommendations

Admin processes should operate in the **same environment** as regular long-running processes, using identical:
- Codebase
- Configuration
- Release versions
- Dependency isolation techniques

For example, if a Ruby web process uses `bundle exec thin start`, database migrations should use `bundle exec rake db:migrate`.

The methodology emphasizes that admin code must be shipped with application code to prevent synchronization problems.

### Deployment Approach

- **Local deployments:** Developers run one-off processes via direct shell commands
- **Production deployments:** Use SSH or remote command execution mechanisms provided by the deployment environment
