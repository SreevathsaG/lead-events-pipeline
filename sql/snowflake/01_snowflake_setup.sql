-- ============================================================
-- Script: 01_snowflake_setup.sql
-- Description: Full Snowflake setup:
--              Warehouse, Database, Schema, Tables
-- ============================================================

-- ----------------------------------------------------------------
-- STEP 1: Create Virtual Warehouse
-- ----------------------------------------------------------------
CREATE WAREHOUSE IF NOT EXISTS LEAD_WH
    WAREHOUSE_SIZE = 'X-SMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE
    COMMENT = 'Warehouse for Lead Management data pipelines';

-- ----------------------------------------------------------------
-- STEP 2: Create Database
-- ----------------------------------------------------------------
CREATE DATABASE IF NOT EXISTS LEAD_MANAGEMENT
    COMMENT = 'Database for lead lifecycle management data';

-- ----------------------------------------------------------------
-- STEP 3: Use the new database and create schema
-- ----------------------------------------------------------------
USE DATABASE LEAD_MANAGEMENT;

CREATE SCHEMA IF NOT EXISTS LEADS_SCHEMA
    COMMENT = 'Schema for raw and transformed lead data';

USE SCHEMA LEADS_SCHEMA;

-- ----------------------------------------------------------------
-- STEP 4: Create Leads table (mirrors SQL Server schema)
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS LEADS (
    ID                              VARCHAR(36)         NOT NULL,
    STATE                           INT                 NOT NULL,
    CREATED_DATE_UTC                TIMESTAMP_NTZ(9)    NULL,
    CANCELLATION_REQUEST_DATE_UTC   TIMESTAMP_NTZ(9)    NULL,
    CANCELLATION_DATE_UTC           TIMESTAMP_NTZ(9)    NULL,
    CANCELLATION_REJECTION_DATE_UTC TIMESTAMP_NTZ(9)    NULL,
    SOLD_EMPLOYEE                   VARCHAR(255)        NULL,
    CANCELLED_EMPLOYEE              VARCHAR(255)        NULL,
    UPDATED_DATE_UTC                TIMESTAMP_NTZ(9)    NOT NULL,
    CONSTRAINT PK_LEADS PRIMARY KEY (ID)
)
COMMENT = 'Raw leads data loaded from SQL Server via ADF';

-- ----------------------------------------------------------------
-- STEP 5: Create LeadEvents table (Python-transformed output)
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS LEAD_EVENTS (
    ID                  VARCHAR(36)         NOT NULL,
    EVENT_TYPE          VARCHAR(100)        NOT NULL,
    EVENT_EMPLOYEE      VARCHAR(255)        NOT NULL,
    EVENT_DATE          TIMESTAMP_NTZ(9)    NOT NULL,
    LEAD_ID             VARCHAR(36)         NOT NULL,
    UPDATED_DATE_UTC    TIMESTAMP_NTZ(9)    NOT NULL,
    CONSTRAINT PK_LEAD_EVENTS PRIMARY KEY (ID)
)
COMMENT = 'Transformed lead lifecycle events computed by Python ETL';

-- ----------------------------------------------------------------
-- STEP 6: Create a watermark table for ADF incremental loads
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS PIPELINE_WATERMARK (
    TABLE_NAME          VARCHAR(100)        NOT NULL,
    LAST_LOADED_UTC     TIMESTAMP_NTZ(9)    NOT NULL,
    CONSTRAINT PK_WATERMARK PRIMARY KEY (TABLE_NAME)
)
COMMENT = 'Tracks high-watermark timestamps for ADF incremental pipeline';

-- Initialize the watermark for LEADS table
INSERT INTO PIPELINE_WATERMARK (TABLE_NAME, LAST_LOADED_UTC)
SELECT 'LEADS', '1900-01-01 00:00:00'::TIMESTAMP_NTZ
WHERE NOT EXISTS (
    SELECT 1 FROM PIPELINE_WATERMARK WHERE TABLE_NAME = 'LEADS'
);

-- ----------------------------------------------------------------
-- STEP 7: Verify setup
-- ----------------------------------------------------------------
SHOW TABLES IN SCHEMA LEADS_SCHEMA;