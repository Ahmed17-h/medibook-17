package medibook.util;

import java.io.InputStream;
import java.util.Properties;

/** Reads config.properties once. No URLs anywhere else in the code. */
public final class Config {
    private static final Properties P = new Properties();
    static {
        try (InputStream in = Config.class.getClassLoader().getResourceAsStream("config.properties")) {
            P.load(in);
        } catch (Exception e) {
            throw new ExceptionInInitializerError(e);
        }
    }
    private Config() {}
    public static String get(String key)  { return P.getProperty(key); }
    public static String clinicName()     { return get("clinic.name"); }
    public static String doctorUrl()      { return get("doctor.url"); }
    public static String patientUrl()     { return get("patient.url"); }
    public static String billingUrl()     { return get("billing.url"); }
    public static String appointmentUrl() { return get("appointment.url"); }
}
