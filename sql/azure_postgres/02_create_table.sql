-- ============================================
-- File: sql/postgres/02_create_table.sql
-- Creates Leads table in PostgreSQL
-- ============================================

-- Connect to LeadManagement database before running this

DROP TABLE IF EXISTS "Leads";

CREATE TABLE "Leads" (
    "Id" UUID PRIMARY KEY,
    "State" INTEGER NOT NULL,
    "CreatedDateUtc" TIMESTAMP NULL,
    "CancellationRequestDateUtc" TIMESTAMP NULL,
    "CancellationDateUtc" TIMESTAMP NULL,
    "CancellationRejectionDateUtc" TIMESTAMP NULL,
    "SoldEmployee" VARCHAR(255),
    "CancelledEmployee" VARCHAR(255),
    "UpdatedDateUtc" TIMESTAMP NOT NULL
);
