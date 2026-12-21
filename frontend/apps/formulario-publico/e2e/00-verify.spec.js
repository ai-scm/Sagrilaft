/**
 * E2E: Verificación de infraestructura Playwright
 * Confirma que el frontend arranca, los mocks interceptan el login
 * y el formulario principal es accesible.
 */
import { test, expect } from '@playwright/test';
import { setupNetworkMocks } from './utils/networkMocks';

test.describe('Verificación Base', () => {
  test('Playwright arranca el frontend y el login funciona con mocks', async ({ page }) => {
    await setupNetworkMocks(page);
    await page.goto('/');

    // Pantalla de ingreso visible
    await expect(page.getByText('Acceso Seguro')).toBeVisible({ timeout: 10000 });

    // Llenar credenciales
    await page.getByPlaceholder('Ej. SAG-3A7F2B1C').fill('MOCK-12345');
    await page.getByPlaceholder('PIN de 8 caracteres').fill('12345678');

    // Login
    await page.getByRole('button', { name: 'Ingresar' }).click();

    // Debe aparecer el formulario principal
    await expect(page.getByText(/FORMULARIO DE VINCULACI/i)).toBeVisible({ timeout: 10000 });
  });

  test('Enlace del correo: entra, quita el token de la dirección y al recargar sigue dentro', async ({ page }) => {
    await setupNetworkMocks(page);
    await page.goto('/#t=TOKEN_VALIDO_789');

    await expect(page.getByText(/FORMULARIO DE VINCULACI/i)).toBeVisible({ timeout: 10000 });
    expect(page.url()).not.toContain('TOKEN_VALIDO_789');

    await page.reload();
    await expect(page.getByText(/FORMULARIO DE VINCULACI/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText('Acceso Seguro')).not.toBeVisible();
  });

  test('Salir vuelve al ingreso y al recargar no entra solo', async ({ page }) => {
    await setupNetworkMocks(page);
    await page.goto('/');
    await page.getByPlaceholder('Ej. SAG-3A7F2B1C').fill('MOCK-12345');
    await page.getByPlaceholder('PIN de 8 caracteres').fill('12345678');
    await page.getByRole('button', { name: 'Ingresar' }).click();
    await expect(page.getByText(/FORMULARIO DE VINCULACI/i)).toBeVisible({ timeout: 10000 });

    await page.getByRole('button', { name: 'Salir' }).click();
    await expect(page.getByText('Cerró su sesión. Para continuar, ingrese con su código de petición y PIN.')).toBeVisible();

    await page.reload();
    await expect(page.getByText('Acceso Seguro')).toBeVisible({ timeout: 10000 });
  });
});
