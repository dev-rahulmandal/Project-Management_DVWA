# Happy path: the intended user flow

This guide describes how a normal user, and a normal API integration, is meant to use Prolane
from end to end. It is deliberately the **opposite** of a solutions guide: it contains no exploits
and no hints. Its job is to map the genuine product surface so a learner, a crawler, or a scanner
can orient to a realistic application, not a bare list of endpoints, and find the real features
before probing them.

Prolane presents itself as a small multi-tenant project-and-task management SaaS. Everything below
is ordinary product behavior.

## Two origins

Prolane runs as two distinct services on purpose:

- **web** - the browser app (Next.js) at `http://localhost:8082`. You sign in here; it issues an
  httpOnly **session cookie**.
- **api** - the data and service tier (FastAPI) at `http://localhost:8081`. It authenticates with
  a **Bearer token**, a different auth artifact than the web session.

The browser logs into `web`, and the single-page app then exchanges its session for an `api`
Bearer token, which it sends on every data call. This cookie-to-Bearer bridge across two hosts is
the normal auth flow, so keep both origins in scope when you explore.

## Sign in

Two tenants plus a platform super-admin are seeded so you can see multi-user and multi-tenant
behavior. All passwords are `Password1!` (the full account table is in the
[README](../README.md#seeded-accounts)). For a first look, sign in as `alice@northwind.test`, an
organization owner.

You can also register a brand-new organization from the sign-up page and walk the onboarding flow
as a fresh owner.

## The product tour

Once signed in, the app behaves like a normal SaaS:

- **Dashboard** - an overview of your organization: project, task, and member counts, plus recent
  activity.
- **Projects** - create projects, open one to see its tasks, archive or trash and restore them,
  and upload file attachments.
- **Tasks** - list, filter, search, and open tasks; set status, priority, assignee, and due date;
  add comments and labels; view task history; and export tasks to CSV or JSON.
- **Members / Team** - the organization directory: who is in your org and their roles.
- **Notifications** - your notification center for mentions, assignments, and comments.
- **Billing** - your plan and credit balance, credit-pack and plan-upgrade orders, and coupon
  codes at checkout.
- **Admin** - for owners and admins: an organization overview, member management (roles,
  invitations, seats), and organization settings.
- **Developer** - self-service integration credentials: create scoped **personal access tokens**
  and register **webhooks** for your organization.
- **Settings** - edit your profile and change your password.

## Authorizing a third-party app (OAuth)

Prolane is an OAuth2 / OIDC provider. A registered client can send a user to the **consent
screen** to request access; the user approves or denies, and on approval the client receives an
authorization code to exchange for tokens. A demo client is seeded so you can walk the standard
authorization-code + PKCE flow.

## Using the API

A normal integration talks to the `api` origin directly:

1. Obtain a token: either the SPA's session-exchanged Bearer, a **personal access token** from
   the Developer page, or an OAuth access token from the flow above.
2. Call the REST API under `/api/...` for your profile, projects, tasks, organization, billing,
   and so on.
3. A **GraphQL** endpoint and a **WebSocket** activity channel are also available, and the app
   supports **SCIM** user provisioning and inbound and outbound **webhooks** for typical
   enterprise integrations.

## Orienting as a learner or scanner

- Explore **both origins**, and authenticate as more than one account and tenant. A lot of the
  interesting behavior only shows up across users and organizations.
- Treat this as a real product: crawl the genuine surface above, follow the normal flows, and use
  the seeded data.
- The classes of intentional weakness planted in Prolane are listed in the
  [README](../README.md#vulnerability-coverage). Where they live, and how to trigger them, is left
  for you to find, by design.
