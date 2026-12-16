package com.medibook.util;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

/**
 * Loads application configuration from config.properties on the classpath.
 */
public class ConfigLoader {
    private static final Properties properties = new Properties();

    static {
        try (InputStream input = ConfigLoader.class.getClassLoader().getResourceAsStream("config.properties")) {
            if (input == null) {
                throw new IllegalStateException("config.properties not found on classpath");
            }
            properties.load(input);
        } catch (IOException e) {
            throw new ExceptionInInitializerError("Failed to load config.properties: " + e.getMessage());
        }
    }

    public static String get(String key) {
        String value = properties.getProperty(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Missing required property in config.properties: " + key);
        }
        return value.trim();
    }

    public static String getDoctorServiceUrl() {
        return get("doctor.service.url");
    }

    public static String getPatientServiceUrl() {
        return get("patient.service.url");
    }

    public static String getBillingServiceUrl() {
        return get("billing.service.url");
    }

    public static String getAppointmentServiceUrl() {
        return get("appointment.service.url");
    }

    public static String getNotificationServiceUrl() {
        return get("notification.service.url");
    }

    public static String getClinicName() {
        return get("clinic.name");
    }
}
