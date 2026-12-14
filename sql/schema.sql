-- =====================================================================
-- SmartHomeHub  |  CS631-001 Deliverable 3  |  Group 4
-- Implements the professor's solution relational schema (Option A for the
-- DEVICE specialization), with attribute names from his ER diagram.
--
-- Only changes, all forced by MySQL:
--   * TRIGGER  -> table TRIGGERS     (TRIGGER is a reserved word)
--   * Condition -> column TCondition (CONDITION is a reserved word)
--   * IS_ACTIVATED-BY -> IS_ACTIVATED_BY (hyphens are not allowed in names)
-- READING keeps TimeStamp from the ER diagram.
-- Target: MySQL 8.0.16 or newer (CHECK constraints enforced).
-- =====================================================================

DROP DATABASE IF EXISTS smarthomehub;
CREATE DATABASE smarthomehub;
USE smarthomehub;

-- CUSTOMER(CID, Name, Address, Email)
CREATE TABLE CUSTOMER (
    CID      INT AUTO_INCREMENT PRIMARY KEY,
    Name     VARCHAR(100) NOT NULL,
    Address  VARCHAR(200),
    Email    VARCHAR(100) NOT NULL,
    CONSTRAINT uq_customer_email UNIQUE (Email)            -- secondary key (D1 constraint 1)
);

-- PLAN(PID, PName, Cost)
CREATE TABLE PLAN (
    PID    INT AUTO_INCREMENT PRIMARY KEY,
    PName  VARCHAR(50)  NOT NULL,
    Cost   DECIMAL(8,2) NOT NULL,
    CONSTRAINT uq_plan_name UNIQUE (PName),                -- secondary key
    CONSTRAINT chk_plan_cost CHECK (Cost >= 0)             -- D1 constraint 6
);

-- HUB(HID, Location, Date, PID, CID)
--   HAS:        CUSTOMER 1:N HUB, hub side (1,1)  -> CID NOT NULL
--   SUBSCRIBES: PLAN     1:N HUB, hub side (1,1)  -> PID NOT NULL
CREATE TABLE HUB (
    HID       INT AUTO_INCREMENT PRIMARY KEY,
    Location  VARCHAR(100) NOT NULL,
    Date      DATE NOT NULL,
    PID       INT NOT NULL,
    CID       INT NOT NULL,
    CONSTRAINT fk_hub_plan     FOREIGN KEY (PID) REFERENCES PLAN(PID)     ON DELETE RESTRICT,
    CONSTRAINT fk_hub_customer FOREIGN KEY (CID) REFERENCES CUSTOMER(CID) ON DELETE CASCADE
);

-- RULE(RID, RName, HID)      ADMINISTERS: HUB 1:N RULE, rule side (1,1)
CREATE TABLE RULE (
    RID    INT AUTO_INCREMENT PRIMARY KEY,
    RName  VARCHAR(100) NOT NULL,
    HID    INT NOT NULL,
    CONSTRAINT fk_rule_hub FOREIGN KEY (HID) REFERENCES HUB(HID) ON DELETE CASCADE
);

-- DEVICE(DID, Status, Category, DevName, HID)   MANAGES: HUB 1:N DEVICE, device side (1,1)
CREATE TABLE DEVICE (
    DID       INT AUTO_INCREMENT PRIMARY KEY,
    Status    VARCHAR(10)  NOT NULL DEFAULT 'Online',
    Category  VARCHAR(30)  NOT NULL,
    DevName   VARCHAR(100) NOT NULL,
    HID       INT NOT NULL,
    CONSTRAINT fk_device_hub FOREIGN KEY (HID) REFERENCES HUB(HID) ON DELETE CASCADE,
    CONSTRAINT chk_device_status CHECK (Status IN ('Online','Offline'))
);

-- Specialization of DEVICE, Option A: each subclass key is DEVICE.DID
CREATE TABLE S_CAMERA (
    SCID        INT PRIMARY KEY,
    Resolution  VARCHAR(20),
    ViewField   INT,                                       -- degrees
    CONSTRAINT fk_cam_device FOREIGN KEY (SCID) REFERENCES DEVICE(DID) ON DELETE CASCADE
);

CREATE TABLE S_LOCK (
    SLID          INT PRIMARY KEY,
    LockType      VARCHAR(30),
    BatteryLevel  INT,
    CONSTRAINT fk_lock_device FOREIGN KEY (SLID) REFERENCES DEVICE(DID) ON DELETE CASCADE,
    CONSTRAINT chk_battery CHECK (BatteryLevel BETWEEN 0 AND 100)         -- D1 constraint 5
);

CREATE TABLE THERMOSTAT (
    THID     INT PRIMARY KEY,
    MinTemp  DECIMAL(5,1),
    MaxTemp  DECIMAL(5,1),
    CONSTRAINT fk_thermo_device FOREIGN KEY (THID) REFERENCES DEVICE(DID) ON DELETE CASCADE,
    CONSTRAINT chk_temp CHECK (MinTemp < MaxTemp)                         -- D1 constraint 4
);

-- ACTION(AID, ActionType, DID)   TARGETS: DEVICE 1:N ACTION, action side (1,1)
CREATE TABLE ACTION (
    AID         INT AUTO_INCREMENT PRIMARY KEY,
    ActionType  VARCHAR(100) NOT NULL,
    DID         INT NOT NULL,
    CONSTRAINT fk_action_device FOREIGN KEY (DID) REFERENCES DEVICE(DID) ON DELETE CASCADE
);

-- TRIGGER(TID, Condition, DID)   INFORMS: DEVICE 1:N TRIGGER, trigger side (0,1)
CREATE TABLE TRIGGERS (
    TID         INT AUTO_INCREMENT PRIMARY KEY,
    TCondition  VARCHAR(200) NOT NULL,
    DID         INT NULL,                                  -- NULL = not tied to a device (e.g. a time trigger)
    CONSTRAINT fk_trigger_device FOREIGN KEY (DID) REFERENCES DEVICE(DID) ON DELETE SET NULL
);

-- EXECUTES(AID, RID)             RULE M:N ACTION
CREATE TABLE EXECUTES (
    AID  INT,
    RID  INT,
    PRIMARY KEY (AID, RID),
    CONSTRAINT fk_exec_action FOREIGN KEY (AID) REFERENCES ACTION(AID) ON DELETE CASCADE,
    CONSTRAINT fk_exec_rule   FOREIGN KEY (RID) REFERENCES RULE(RID)   ON DELETE CASCADE
);

-- IS_ACTIVATED_BY(TID, RID)      RULE M:N TRIGGER
CREATE TABLE IS_ACTIVATED_BY (
    TID  INT,
    RID  INT,
    PRIMARY KEY (TID, RID),
    CONSTRAINT fk_iab_trigger FOREIGN KEY (TID) REFERENCES TRIGGERS(TID) ON DELETE CASCADE,
    CONSTRAINT fk_iab_rule    FOREIGN KEY (RID) REFERENCES RULE(RID)     ON DELETE CASCADE
);

-- READING(ReadID, DID, ReadingType, Value, TimeStamp)   weak entity, PRODUCES
CREATE TABLE READING (
    ReadID       INT,
    DID          INT,
    ReadingType  VARCHAR(30) NOT NULL,
    Value        DECIMAL(10,2),
    TimeStamp    DATETIME NOT NULL,
    PRIMARY KEY (ReadID, DID),
    CONSTRAINT fk_reading_device FOREIGN KEY (DID) REFERENCES DEVICE(DID) ON DELETE CASCADE
);

-- EVENT(EID, DID, TimeStamp, Description)                weak entity, GENERATES
CREATE TABLE EVENT (
    EID          INT,
    DID          INT,
    TimeStamp    DATETIME NOT NULL,
    Description  VARCHAR(200),
    PRIMARY KEY (EID, DID),
    CONSTRAINT fk_event_device FOREIGN KEY (DID) REFERENCES DEVICE(DID) ON DELETE CASCADE
);

-- Indexes that speed up the reports
CREATE INDEX idx_event_time  ON EVENT (TimeStamp);
CREATE INDEX idx_device_cat  ON DEVICE (Category);
