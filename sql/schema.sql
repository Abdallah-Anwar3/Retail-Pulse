-- RetailPulse: idempotent SQL Server database setup and safe schema upgrade.
-- Preserve all rows, including cancellations and negative prices.
-- Do not DROP the table or remove existing sales.

IF DB_ID(N'RetailPulseDB') IS NULL
    CREATE DATABASE RetailPulseDB;
GO

USE RetailPulseDB;
GO

IF OBJECT_ID(N'dbo.Sales', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Sales (
        SaleID         INT IDENTITY(1,1) PRIMARY KEY,
        InvoiceNo      NVARCHAR(30) NOT NULL,
        StockCode      NVARCHAR(30) NOT NULL,
        Description    NVARCHAR(255) NULL,
        Quantity       INT NOT NULL CHECK (Quantity <> 0),
        InvoiceDate    DATETIME2(0) NOT NULL,
        UnitPrice      DECIMAL(18,6) NOT NULL,
        CustomerID     NVARCHAR(30) NULL,
        Country        NVARCHAR(80) NOT NULL,
        [Source]       NVARCHAR(12) NOT NULL DEFAULT N'manual',
        SourceRowIndex INT NULL,
        CreatedAt      DATETIME2(0) NOT NULL DEFAULT SYSUTCDATETIME()
    );
END;
GO

-- The initial Sales table rejected negative UnitPrice.
-- Build dynamic SQL in a variable: EXEC() cannot concatenate QUOTENAME() here.
DECLARE @dropPriceChecks NVARCHAR(MAX) = N'';

SELECT @dropPriceChecks = @dropPriceChecks
    + N'ALTER TABLE dbo.Sales DROP CONSTRAINT ' + QUOTENAME(cc.name) + N';'
FROM sys.check_constraints AS cc
WHERE cc.parent_object_id = OBJECT_ID(N'dbo.Sales', N'U')
  AND CHARINDEX(N'UnitPrice', cc.definition) > 0;

IF LEN(@dropPriceChecks) > 0
    EXEC sys.sp_executesql @dropPriceChecks;
GO

-- SQL Server stores exact source prices at six decimal places.
IF EXISTS (
    SELECT 1
    FROM sys.columns
    WHERE object_id = OBJECT_ID(N'dbo.Sales', N'U')
      AND name = N'UnitPrice'
      AND (precision <> 18 OR scale <> 6)
)
BEGIN
    ALTER TABLE dbo.Sales ALTER COLUMN UnitPrice DECIMAL(18,6) NOT NULL;
END;
GO

-- Separate batch avoids compilation against the earlier column layout.
IF COL_LENGTH(N'dbo.Sales', N'SourceRowIndex') IS NULL
BEGIN
    ALTER TABLE dbo.Sales ADD SourceRowIndex INT NULL;
END;
GO

-- Separate dynamic SQL ensures the newly added column is resolvable.
-- A filtered unique index permits NULL for manually entered records.
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE object_id = OBJECT_ID(N'dbo.Sales', N'U')
      AND name = N'UX_Sales_SourceRowIndex'
)
BEGIN
    EXEC sys.sp_executesql N'
        CREATE UNIQUE NONCLUSTERED INDEX UX_Sales_SourceRowIndex
        ON dbo.Sales (SourceRowIndex)
        WHERE SourceRowIndex IS NOT NULL;';
END;
GO

-- Final verification
SELECT
    DB_NAME() AS DatabaseName,
    COUNT(*) AS CurrentRows
FROM dbo.Sales;

SELECT
    c.name AS ColumnName,
    TYPE_NAME(c.user_type_id) AS DataType,
    c.precision AS [Precision],
    c.scale AS Scale
FROM sys.columns AS c
WHERE c.object_id = OBJECT_ID(N'dbo.Sales', N'U')
  AND c.name IN (N'UnitPrice', N'SourceRowIndex')
ORDER BY c.name;

SELECT
    name AS IndexName
FROM sys.indexes
WHERE object_id = OBJECT_ID(N'dbo.Sales', N'U')
  AND name = N'UX_Sales_SourceRowIndex';
