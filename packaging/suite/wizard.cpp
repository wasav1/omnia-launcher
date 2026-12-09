// Asistente de Omnia Game Suite (diseño «B · Estudio»): instalar, actualizar, reparar y desinstalar.
// Uso: omnia-installer CARPETA [--uninstall]
#include <QtWidgets>

static QProcessEnvironment hostEnvironment()
{
    auto env = QProcessEnvironment::systemEnvironment();
    for (const auto *key : {"LD_LIBRARY_PATH", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"})
        env.remove(QString::fromLatin1(key));
    return env;
}

static void detach(const QString &program, const QStringList &arguments)
{
    QProcess process;
    process.setProcessEnvironment(hostEnvironment());
    process.setProgram(program);
    process.setArguments(arguments);
    process.setStandardOutputFile(QProcess::nullDevice());
    process.setStandardErrorFile(QProcess::nullDevice());
    process.startDetached();
}

static QString capture(const QString &program, const QStringList &arguments)
{
    QProcess process;
    process.setProcessEnvironment(hostEnvironment());
    process.start(program, arguments);
    return process.waitForFinished(15000) && process.exitCode() == 0
        ? QString::fromUtf8(process.readAllStandardOutput()).trimmed() : QString();
}

static QLabel *label(const QString &text, const char *name = "")
{
    auto *item = new QLabel(text);
    item->setObjectName(name);
    item->setTextFormat(Qt::PlainText);
    item->setWordWrap(true);
    return item;
}

// Tarjeta de cristal: título, explicación y, a la derecha, un control o una etiqueta.
class Card : public QFrame {
public:
    QVBoxLayout *text;
    QHBoxLayout *row;
    QAbstractButton *toggle = nullptr;
    Card(const QString &title, const QString &detail)
    {
        setObjectName("card");
        row = new QHBoxLayout(this);
        row->setContentsMargins(15, 10, 15, 10);
        row->setSpacing(12);
        text = new QVBoxLayout;
        text->setSpacing(2);
        if (!title.isEmpty()) text->addWidget(label(title, "cardTitle"));
        if (!detail.isEmpty()) text->addWidget(label(detail, "muted"));
        row->addLayout(text, 1);
    }
    void tag(const QString &value, const char *name = "tag") { row->addWidget(label(value, name), 0, Qt::AlignVCenter); }
    void choose(QAbstractButton *button, bool checked)
    {
        toggle = button;
        toggle->setChecked(checked);
        toggle->setAccessibleName(findChild<QLabel *>()->text());
        row->insertWidget(0, toggle);
        setCursor(Qt::PointingHandCursor);
        setProperty("selected", checked);
        QObject::connect(toggle, &QAbstractButton::toggled, this, [this](bool on) {
            setProperty("selected", on);
            style()->unpolish(this);
            style()->polish(this);
        });
    }
    void mousePressEvent(QMouseEvent *) override { if (toggle) toggle->click(); }
};

enum Flow { Install, Update, Repair, Remove, Blocked };

class Studio : public QWidget {
public:
    QDir payload;
    QString version, previous;
    Flow flow = Install;
    int step = 0;
    bool busy = false;
    bool removeOnly = false;
    bool restarted = false;
    // Elecciones
    QString installRoot, libraryRoot;
    bool scan = true, dux = true, confirmed = false;
    int level = 0;
    QJsonObject plan;
    // Ejecución
    QString output, failure;
    int phase = 0;

    QVBoxLayout *side, *body;
    QProcess *process = nullptr;
    QProgressBar *bar = nullptr;
    QList<QLabel *> phaseLabels;
    QPlainTextEdit *log = nullptr;

    Studio(const QDir &folder, bool uninstall) : payload(folder), removeOnly(uninstall)
    {
        setWindowTitle(uninstall ? QObject::tr("Desinstalar Omnia") : QString("Omnia Game Suite"));
        setWindowIcon(QIcon(payload.filePath("omnia-icon.svg")));
        setFixedSize(960, 620);
        auto *root = new QHBoxLayout(this);
        root->setContentsMargins(0, 0, 0, 0);
        root->setSpacing(0);
        auto *nav = new QFrame;
        nav->setObjectName("nav");
        nav->setFixedWidth(225);
        side = new QVBoxLayout(nav);
        side->setContentsMargins(14, 20, 14, 18);
        side->setSpacing(5);
        root->addWidget(nav);
        body = new QVBoxLayout;
        body->setContentsMargins(30, 28, 30, 20);
        body->setSpacing(10);
        root->addLayout(body, 1);
        detect();
        render();
    }

    void detect()
    {
        QFile file(payload.filePath("version"));
        if (file.open(QIODevice::ReadOnly)) version = QString::fromUtf8(file.readAll()).trimmed();
        const QStringList fields = capture("/usr/bin/pacman", {"-Q", "omnia-app"}).split(' ');
        previous = fields.size() == 2 ? fields[1] : QString();
        if (removeOnly) {
            if (version.isEmpty()) version = previous;
            flow = Remove;
            readPlan();
            return;
        }
        if (previous.isEmpty()) {
            QFile legacy(QDir::home().filePath(".local/lib/omnia/omnia/__init__.py"));
            if (legacy.open(QIODevice::ReadOnly)) {
                const QRegularExpression pattern(R"(__version__\s*=\s*["']([0-9.]+)["'])");
                previous = pattern.match(QString::fromUtf8(legacy.readAll())).captured(1);
            }
        }
        readFolders();
        dux = QFileInfo::exists("/usr/bin/dms");
        if (!compatible()) flow = Blocked;
        else if (previous.isEmpty()) flow = Install;
        else {
            const int comparison = capture("/usr/bin/vercmp", {version, previous}).toInt();
            flow = comparison > 0 ? Update : comparison == 0 ? Repair : Blocked;
        }
    }

    // Al reinstalar se proponen las carpetas que Omnia ya tenía guardadas.
    void readFolders()
    {
        QString base = qEnvironmentVariable("XDG_CONFIG_HOME");
        if (!QDir::isAbsolutePath(base)) base = QDir::home().filePath(".config");
        QFile file(base + "/omnia/config.json");
        if (!file.open(QIODevice::ReadOnly)) return;
        const QJsonObject config = QJsonDocument::fromJson(file.readAll()).object();
        auto existing = [](const QString &path) { return QDir::isAbsolutePath(path) && QFileInfo(path).isDir() ? path : QString(); };
        installRoot = existing(config["install_root"].toString());
        libraryRoot = existing(config["external_roots"].toArray().first().toString());
    }

    static bool hyprland()
    {
        return qEnvironmentVariable("XDG_CURRENT_DESKTOP").contains("Hyprland", Qt::CaseInsensitive)
            || !qEnvironmentVariableIsEmpty("HYPRLAND_INSTANCE_SIGNATURE");
    }
    static bool tools() { return QFileInfo::exists("/usr/bin/pacman") && QFileInfo::exists("/usr/bin/pkexec"); }
    static bool compatible() { return hyprland() && tools(); }

    void readPlan()
    {
        plan = QJsonDocument::fromJson(capture("/usr/bin/python3", {payload.filePath("uninstall.py"), "plan"}).toUtf8()).object();
    }

    QStringList steps() const
    {
        switch (flow) {
        case Install: return {QObject::tr("Sistema"), QObject::tr("Biblioteca"), QObject::tr("Instalación"), QObject::tr("Tiendas"), QObject::tr("Listo")};
        case Update: return {QObject::tr("Revisar"), QObject::tr("Actualización"), QObject::tr("Listo")};
        case Repair: return {QObject::tr("Estado"), QObject::tr("Reparación"), QObject::tr("Listo")};
        case Remove: return {QObject::tr("Alcance"), QObject::tr("Revisar"), QObject::tr("Desinstalación"), QObject::tr("Listo")};
        default: return {QObject::tr("Sistema")};
        }
    }
    int runStep() const { return flow == Install || flow == Remove ? 2 : 1; }

    QStringList phases() const
    {
        if (flow == Remove) return {QObject::tr("Comprobando lo que se conserva"), QObject::tr("Autorización (Polkit)"), QObject::tr("Retirando paquetes"), QObject::tr("Deteniendo el servicio"), QObject::tr("Limpiando lo elegido")};
        if (flow == Install) return {QObject::tr("Comprobando el sistema"), QObject::tr("Autorización (Polkit)"), QObject::tr("Instalando paquetes"), QObject::tr("Activando el servicio"), QObject::tr("Preparando la biblioteca")};
        return {QObject::tr("Comprobando la versión"), QObject::tr("Autorización (Polkit)"), QObject::tr("Instalando paquetes")};
    }

    static void clear(QLayout *layout)
    {
        while (QLayoutItem *item = layout->takeAt(0)) {
            if (item->widget()) { item->widget()->hide(); item->widget()->deleteLater(); }
            if (item->layout()) clear(item->layout());
            delete item;
        }
    }

    void go(int next) { step = next; render(); }
    void start(Flow next)
    {
        flow = next;
        confirmed = false;
        restarted = false;
        failure.clear();
        if (next == Remove) readPlan();
        go(0);
    }

    void renderSide()
    {
        clear(side);
        auto *brand = new QHBoxLayout;
        auto *logo = new QLabel;
        logo->setPixmap(QIcon(payload.filePath("omnia-icon.svg")).pixmap(36, 36));
        brand->addWidget(logo);
        auto *name = new QVBoxLayout;
        name->setSpacing(0);
        name->addWidget(label("Omnia", "cardTitle"));
        name->addWidget(label(version, "muted"));
        brand->addLayout(name, 1);
        side->addLayout(brand);
        side->addSpacing(14);
        if (!previous.isEmpty() && flow != Install && flow != Blocked && !removeOnly && !(flow == Remove && step == 3)
            && capture("/usr/bin/vercmp", {version, previous}).toInt() >= 0) {
            side->addWidget(label(QObject::tr("Mantenimiento"), "muted"));
            const Flow main = capture("/usr/bin/vercmp", {version, previous}).toInt() > 0 ? Update : Repair;
            for (const Flow target : {main, Remove}) {
                auto *button = new QPushButton(target == Remove ? QObject::tr("Desinstalar")
                    : target == Update ? QObject::tr("Actualizar") : QObject::tr("Reparar"));
                button->setObjectName("navButton");
                button->setProperty("current", flow == target);
                button->setEnabled(!busy);
                connect(button, &QPushButton::clicked, this, [this, target] { start(target); });
                side->addWidget(button);
            }
            side->addSpacing(12);
        }
        const QStringList names = steps();
        for (int i = 0; i < names.size(); ++i)
            side->addWidget(label((i < step ? QString("✓") : QString::number(i + 1)) + "   " + names[i],
                                  i == step ? "stepNow" : i < step ? "stepDone" : "step"));
        side->addStretch();
        side->addWidget(label(QObject::tr("Tus juegos y partidas nunca se tocan."), "muted"));
    }

    void heading(const QString &title, const QString &hint)
    {
        body->addWidget(label(title, "heading"));
        body->addWidget(label(hint, "muted"));
        body->addSpacing(6);
    }

    Card *card(const QString &title, const QString &detail)
    {
        auto *item = new Card(title, detail);
        body->addWidget(item);
        return item;
    }

    void check(const QString &title, const QString &detail, bool ok, const QString &value)
    {
        card(title, detail)->tag(value, ok ? "good" : "bad");
    }

    QPushButton *button(const QString &text, const char *name, std::function<void()> action)
    {
        auto *item = new QPushButton(text);
        item->setObjectName(name);
        connect(item, &QPushButton::clicked, this, action);
        return item;
    }

    void footer(QPushButton *secondary, QPushButton *primary, const QString &note = QString())
    {
        body->addStretch();
        if (!note.isEmpty()) body->addWidget(label(note, "muted"));
        auto *line = new QFrame;
        line->setObjectName("line");
        line->setFixedHeight(1);
        body->addWidget(line);
        body->addSpacing(5);
        auto *row = new QHBoxLayout;
        row->addStretch();
        if (secondary) row->addWidget(secondary);
        if (primary) { row->addWidget(primary); primary->setDefault(true); primary->setFocus(); }
        body->addLayout(row);
    }

    void render()
    {
        clear(body);
        bar = nullptr;
        log = nullptr;
        phaseLabels.clear();
        renderSide();
        update();
        if (step == runStep() && flow != Blocked) renderRun();
        else if (flow == Install) renderInstall();
        else if (flow == Remove) renderRemove();
        else if (flow == Blocked) renderBlocked();
        else renderMaintenance();
    }

    QString polkitNote() const { return QObject::tr("Se abrirá la ventana de autorización del sistema."); }

    void renderBlocked()
    {
        const bool newer = compatible();
        heading(newer ? QObject::tr("Ya tienes una versión más reciente") : QObject::tr("Este equipo no es compatible"),
                newer ? QObject::tr("Tienes Omnia %1 y este instalador contiene %2.").arg(previous, version)
                      : QObject::tr("Esta edición necesita Hyprland sobre Arch Linux o un derivado."));
        check(QObject::tr("Sesión de Hyprland"), QString(), hyprland(), hyprland() ? QObject::tr("Correcto") : QObject::tr("Falta"));
        check(QObject::tr("pacman y Polkit"), QString(), tools(), tools() ? QObject::tr("Correcto") : QObject::tr("Falta"));
        footer(previous.isEmpty() || !tools() ? nullptr : button(QObject::tr("Desinstalar…"), "plain", [this] { start(Remove); }),
               button(QObject::tr("Cerrar"), "primary", [this] { close(); }));
    }

    Card *folder(const QString &title, QString &value)
    {
        auto *item = card(title, value.isEmpty() ? QObject::tr("Sin elegir · opcional") : value);
        if (!value.isEmpty())
            item->row->addWidget(button(QObject::tr("Quitar"), "plain", [this, &value] { value.clear(); render(); }));
        item->row->addWidget(button(QObject::tr("Elegir carpeta"), "plain", [this, &value, title] {
            const QString path = QFileDialog::getExistingDirectory(this, title, QDir::homePath());
            if (!path.isEmpty()) { value = path; render(); }
        }));
        return item;
    }

    void option(const QString &title, const QString &detail, bool &value, bool enabled = true)
    {
        auto *item = card(title, detail);
        auto *box = new QCheckBox;
        box->setEnabled(enabled);
        item->choose(box, value);
        connect(box, &QCheckBox::toggled, this, [&value](bool on) { value = on; });
    }

    void renderInstall()
    {
        const bool duxAvailable = QFileInfo::exists("/usr/bin/dms");
        if (step == 0) {
            heading(QObject::tr("Todos tus juegos, en un solo lugar"), QObject::tr("Omnia %1 · Desktop, Big Mode y servicio local").arg(version));
            check(QObject::tr("Sesión de Hyprland"), QObject::tr("pacman y Polkit disponibles"), true, QObject::tr("Compatible"));
            check(duxAvailable ? QObject::tr("Dux detectado") : QObject::tr("Dux no detectado"),
                  duxAvailable ? QObject::tr("Se puede añadir el panel rápido") : QObject::tr("El panel rápido es opcional"),
                  true, QObject::tr("Opcional"));
            footer(button(QObject::tr("Cancelar"), "plain", [this] { close(); }),
                   button(QObject::tr("Continuar"), "primary", [this] { go(1); }));
        } else if (step == 1) {
            heading(QObject::tr("Prepara tu biblioteca"), QObject::tr("Todo se puede cambiar después en Ajustes."));
            folder(QObject::tr("Carpeta para instalar ports"), installRoot);
            folder(QObject::tr("Carpeta de juegos existente"), libraryRoot);
            option(QObject::tr("Buscar juegos al terminar"), QObject::tr("Tiendas, emuladores y tus carpetas"), scan);
            option(QObject::tr("Integrar el panel rápido de Dux"), QObject::tr("Botón en la barra y pestaña del panel"), dux, duxAvailable);
            footer(button(QObject::tr("Atrás"), "plain", [this] { go(0); }),
                   button(QObject::tr("Instalar Omnia"), "primary", [this] { run(); }), polkitNote());
        } else if (step == 3) {
            heading(QObject::tr("Conecta tus tiendas"), QObject::tr("Opcional. También puedes conectar cuentas desde Ajustes."));
            auto *item = card(QObject::tr("Cuentas de tiendas"), QObject::tr("Steam, Epic Games, GOG y Amazon Games. Inicia sesión en la ventana de la tienda."));
            item->row->addWidget(button(QObject::tr("Abrir cuentas de tiendas"), "plain", [] { detach("/usr/bin/omnia-ui", {"--setup-stores"}); }));
            footer(nullptr, button(QObject::tr("Continuar"), "primary", [this] { go(4); }));
        } else {
            heading(QObject::tr("Omnia está listo"), QObject::tr("Elige cómo quieres empezar."));
            // Dux no deja que otro programa añada widgets a su barra: el último paso lo hace el usuario.
            auto *duxStep = card(QString(), QObject::tr("Último paso para el panel rápido: en Ajustes de Dux → Complementos, "
                                                        "activa «Panel de Omnia». Después, en Widgets de la barra → Agregar widget, "
                                                        "añade «Panel de Omnia»."));
            auto *duxSettings = button(QObject::tr("Abrir Ajustes de Dux"), "plain", [] { detach("/usr/bin/dms", {"ipc", "call", "settings", "focusOrToggle"}); });
            body->addWidget(duxSettings, 0, Qt::AlignLeft);
            const bool showDux = dux && QFileInfo::exists("/usr/bin/dms");
            duxStep->setVisible(showDux);
            duxSettings->setVisible(showDux);
            auto *desktop = card("Desktop", QObject::tr("Con ratón y teclado"));
            desktop->row->addWidget(button(QObject::tr("Abrir Desktop"), "plain", [] { detach("/usr/bin/omnia-ui", {"--manager"}); }));
            auto *bigMode = card("Big Mode", QObject::tr("Con mando, a pantalla completa"));
            bigMode->row->addWidget(button(QObject::tr("Abrir Big Mode"), "plain", [] { detach("/usr/bin/omnia-ui", {"--window"}); }));
            footer(nullptr, button(QObject::tr("Cerrar"), "primary", [this] { close(); }));
        }
    }

    void renderMaintenance()
    {
        const bool updating = flow == Update;
        if (step == 0) {
            heading(updating ? QObject::tr("Hay una versión nueva") : QObject::tr("Omnia ya está al día"),
                    updating ? QObject::tr("%1 → %2").arg(previous, version)
                             : QObject::tr("Tienes la %1, la misma de este instalador.").arg(previous));
            check(QObject::tr("Biblioteca, cuentas y preferencias"), QObject::tr("No se modifican"), true, QObject::tr("Se conservan"));
            check(updating ? QObject::tr("Paquetes de Omnia") : QObject::tr("Reparar"),
                  updating ? QObject::tr("Núcleo, aplicación e integración con Hyprland")
                           : QObject::tr("Reinstala los paquetes sin tocar tus datos"), true, version);
            footer(button(QObject::tr("Cerrar"), "plain", [this] { close(); }),
                   button(updating ? QObject::tr("Actualizar Omnia") : QObject::tr("Reparar Omnia"), "primary", [this] { run(); }), polkitNote());
        } else if (restarted) {
            heading(QObject::tr("Omnia se ha reiniciado"), QObject::tr("Ya usas la %1.").arg(version));
            check(QObject::tr("Biblioteca y cuentas"), QObject::tr("Sin cambios"), true, QObject::tr("Conservadas"));
            footer(nullptr, button(QObject::tr("Cerrar"), "primary", [this] { close(); }));
        } else {
            heading(updating ? QObject::tr("Actualización lista") : QObject::tr("Reparación lista"),
                    QObject::tr("Reinicia Omnia para usar la %1.").arg(version));
            check(QObject::tr("Biblioteca y cuentas"), QObject::tr("Sin cambios"), true, QObject::tr("Conservadas"));
            auto *later = button(QObject::tr("Más tarde"), "plain", [this] { close(); });
            auto *restart = button(QObject::tr("Reiniciar ahora"), "primary", [] {});
            connect(restart, &QPushButton::clicked, this, [this, later, restart] { restartOmnia(later, restart); });
            footer(later, restart);
        }
    }

    // Se espera a que termine: así su salida no acaba en la terminal y un fallo se ve aquí.
    void restartOmnia(QPushButton *later, QPushButton *restart)
    {
        busy = true;
        later->setEnabled(false);
        restart->setEnabled(false);
        auto *job = new QProcess(this);
        job->setProcessEnvironment(hostEnvironment());
        job->setProcessChannelMode(QProcess::MergedChannels);
        auto done = [this, job, later, restart](bool ok) {
            busy = false;
            job->deleteLater();
            if (ok) { restarted = true; render(); return; }
            later->setEnabled(true);
            restart->setEnabled(true);
            QMessageBox::warning(this, windowTitle(), QObject::tr("No se pudo reiniciar Omnia. Ciérralo y ábrelo de nuevo."));
        };
        connect(job, &QProcess::errorOccurred, this, [done](QProcess::ProcessError error) {
            if (error == QProcess::FailedToStart) done(false);
        });
        connect(job, &QProcess::finished, this, [done](int code, QProcess::ExitStatus status) {
            done(code == 0 && status == QProcess::NormalExit);
        });
        job->start("/usr/bin/omnia-suite-update", {"--restart-installed"});
    }

    QString bytes(const char *key) const { return QLocale().formattedDataSize(qint64(plan[key].toDouble()), 1, QLocale::DataSizeTraditionalFormat); }

    void renderRemove()
    {
        const bool ready = !plan.isEmpty() && !plan["packages"].toArray().isEmpty();
        if (step == 0) {
            heading(QObject::tr("¿Cuánto quieres quitar?"), QObject::tr("En todos los casos tus juegos y partidas se quedan donde están."));
            const QString titles[] = {QObject::tr("Quitar solo la aplicación"), QObject::tr("Quitar aplicación y caché"), QObject::tr("Quitar todo lo de Omnia")};
            const QString details[] = {QObject::tr("Conserva biblioteca, cuentas y ajustes para volver más tarde"),
                                       QObject::tr("Además borra portadas y catálogo descargados"),
                                       QObject::tr("Además borra biblioteca, ajustes, historial y sesiones de tiendas")};
            const QString tags[] = {QString(), plan.isEmpty() ? QString() : bytes("cache"), plan.isEmpty() ? QString() : bytes("config")};
            auto *group = new QButtonGroup(body->parentWidget());
            for (int i = 0; i < 3; ++i) {
                auto *item = card(titles[i], details[i]);
                auto *radio = new QRadioButton;
                group->addButton(radio);
                if (!tags[i].isEmpty()) item->tag("+ " + tags[i]);
                item->choose(radio, level == i);
                connect(radio, &QRadioButton::toggled, this, [this, i](bool on) { if (on) level = i; });
            }
            if (!ready) body->addWidget(label(QObject::tr("No se encontró una instalación de Omnia que retirar."), "bad"));
            auto *next = button(QObject::tr("Revisar"), "primary", [this] { confirmed = false; go(1); });
            next->setEnabled(ready);
            footer(button(QObject::tr("Cancelar"), "plain", [this] { close(); }), next);
        } else if (step == 1) {
            heading(QObject::tr("Revisa antes de borrar"), QObject::tr("Cierra Omnia y tus juegos antes de continuar."));
            QStringList gone{QObject::tr("Paquetes de Omnia, servicio y accesos del menú")};
            if (plan["dux"].toBool()) gone << QObject::tr("Panel de Omnia en Dux");
            if (level > 0) gone << QObject::tr("Caché (%1)").arg(bytes("cache"));
            if (level > 1) gone << QObject::tr("Biblioteca, ajustes y sesiones de tiendas (%1)").arg(bytes("config"));
            QStringList kept{QObject::tr("Tus juegos, ports y ROMs"), QObject::tr("Partidas y respaldos"), QObject::tr("Emuladores y otras tiendas")};
            if (level < 2) kept << QObject::tr("Biblioteca, cuentas y ajustes");
            auto *columns = new QHBoxLayout;
            auto *left = new Card(QObject::tr("Se eliminará"), "− " + gone.join("\n− "));
            auto *right = new Card(QObject::tr("No se toca"), "✓ " + kept.join("\n✓ "));
            left->text->addStretch();
            right->text->addStretch();
            columns->addWidget(left, 1);
            columns->addWidget(right, 1);
            body->addLayout(columns);
            auto *remove = button(QObject::tr("Desinstalar"), "danger", [this] { if (confirmed) run(); });
            remove->setEnabled(confirmed);
            auto *item = card(QObject::tr("Entiendo lo que se va a borrar"),
                              level > 1 ? QObject::tr("Los ajustes y la biblioteca no se podrán recuperar")
                                        : QObject::tr("Puedes volver a instalar Omnia cuando quieras"));
            auto *box = new QCheckBox;
            item->choose(box, confirmed);
            connect(box, &QCheckBox::toggled, remove, [this, remove](bool on) { confirmed = on; remove->setEnabled(on); });
            footer(button(QObject::tr("Atrás"), "plain", [this] { go(0); }), remove, polkitNote());
            remove->setDefault(false);
            box->setFocus();
        } else {
            heading(QObject::tr("Omnia se ha desinstalado"),
                    level < 2 ? QObject::tr("Tu biblioteca y tus ajustes siguen guardados.") : QObject::tr("Tus juegos siguen intactos."));
            check(QObject::tr("Juegos y partidas"), QObject::tr("No se ha borrado ninguno"), true, QObject::tr("Intactos"));
            footer(nullptr, button(QObject::tr("Cerrar"), "primary", [this] { close(); }));
        }
    }

    void renderRun()
    {
        const bool removing = flow == Remove;
        heading(!failure.isEmpty() ? QObject::tr("No se completó")
                    : removing ? QObject::tr("Desinstalando Omnia") : QObject::tr("Instalando Omnia"),
                failure.isEmpty() ? QObject::tr("No cierres esta ventana hasta que termine.") : failure);
        bar = new QProgressBar;
        bar->setTextVisible(false);
        bar->setRange(0, phases().size());
        body->addWidget(bar);
        for (const QString &name : phases()) {
            phaseLabels << label(name, "step");
            body->addWidget(phaseLabels.last());
        }
        auto *details = button(QObject::tr("Ver detalles técnicos"), "link", [this] { log->setVisible(!log->isVisible()); });
        body->addWidget(details, 0, Qt::AlignLeft);
        log = new QPlainTextEdit(output);
        log->setReadOnly(true);
        log->setFixedHeight(120);
        body->addWidget(log);
        log->setVisible(!failure.isEmpty());
        showPhase(phase);
        if (failure.isEmpty()) footer(nullptr, nullptr);
        else footer(button(QObject::tr("Cerrar"), "plain", [this] { close(); }),
                    button(QObject::tr("Reintentar"), "primary", [this] { run(); }));
    }

    void showPhase(int value)
    {
        phase = value;
        if (!bar) return;
        bar->setValue(value);
        const QStringList names = phases();
        for (int i = 0; i < phaseLabels.size(); ++i) {
            auto *item = phaseLabels[i];
            item->setText((i < value ? "✓   " : i == value ? "●   " : "○   ") + names[i]);
            item->setObjectName(i < value ? "stepDone" : i == value ? "phaseNow" : "step");
            item->style()->unpolish(item);
            item->style()->polish(item);
        }
    }

    void run()
    {
        if (busy) return;
        busy = true;
        failure.clear();
        output.clear();
        phase = 0;
        step = runStep();
        render();
        process = new QProcess(this);
        process->setProcessEnvironment(hostEnvironment());
        process->setProcessChannelMode(QProcess::MergedChannels);
        connect(process, &QProcess::readyReadStandardOutput, this, [this] {
            while (process->canReadLine()) readLine(QString::fromUtf8(process->readLine()).trimmed());
        });
        connect(process, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
            if (error == QProcess::FailedToStart) finish(-1);
        });
        connect(process, &QProcess::finished, this, [this](int code, QProcess::ExitStatus status) {
            readLine(QString::fromUtf8(process->readAll()).trimmed());
            finish(status == QProcess::NormalExit ? code : -1);
        });
        if (flow == Remove)
            process->start("/usr/bin/python3", {payload.filePath("uninstall.py"), "run", QString::number(level)});
        else {
            QStringList arguments{payload.filePath("apply.sh")};
            if (flow == Install) arguments << (dux ? "dux" : "") << installRoot << libraryRoot << (scan ? "scan" : "");
            else arguments << "update";
            process->start("/usr/bin/bash", arguments);
        }
    }

    // «::omnia:: N» marca la fase; lo demás es salida técnica.
    void readLine(const QString &line)
    {
        if (line.isEmpty()) return;
        if (line.startsWith("::omnia:: ")) { showPhase(line.mid(10).toInt()); return; }
        if (phase == 1) showPhase(2);  // pacman solo escribe cuando Polkit ya autorizó
        output += line + '\n';
        if (log) log->appendPlainText(line);
    }

    void finish(int code)
    {
        if (!busy) return;
        busy = false;
        process->deleteLater();
        if (code == 0) { go(step + 1); return; }
        failure = code == 126 || code == 127
            ? QObject::tr("No se autorizó la operación. No se modificó nada.")
            : QObject::tr("Revisa los detalles técnicos y vuelve a intentarlo.");
        render();
    }

    void closeEvent(QCloseEvent *event) override { if (busy) event->ignore(); else event->accept(); }

    void paintEvent(QPaintEvent *) override
    {
        QPainter painter(this);
        painter.fillRect(rect(), QColor("#0b0f14"));
        auto glow = [&](QPointF center, qreal radius, QColor color) {
            QRadialGradient gradient(center, radius);
            gradient.setColorAt(0, color);
            color.setAlpha(0);
            gradient.setColorAt(1, color);
            painter.fillRect(rect(), gradient);
        };
        const bool removing = flow == Remove;
        glow({110, 40}, 480, removing ? QColor(138, 74, 110, 105) : QColor(103, 121, 218, 120));
        glow({890, removing ? 500.0 : 120.0}, 440, removing ? QColor(201, 96, 79, 75) : QColor(47, 184, 201, 80));
        glow({580, 690}, 460, removing ? QColor(0, 0, 0, 0) : QColor(77, 163, 255, 62));
    }
};

static const char *const STYLE = R"(
    QWidget { color:#eef5ff; font-family:"Hanken Grotesk"; font-size:14px; }
    QFileDialog, QPlainTextEdit { background:#101823; }
    QLabel { background:transparent; }
    QLabel#heading { font-size:28px; font-weight:700; }
    QLabel#muted { color:#9db3ca; font-size:13px; }
    QLabel#cardTitle { font-weight:700; }
    QLabel#tag, QLabel#good, QLabel#bad { background:rgba(255,255,255,20); border-radius:9px; padding:2px 9px; font-size:12px; }
    QLabel#good { color:#7ee0a1; }
    QLabel#bad { color:#f5958c; }
    QLabel#step, QLabel#stepNow, QLabel#stepDone, QLabel#phaseNow { padding:6px 11px; color:#8ba1b9; border-radius:9px; }
    QLabel#stepNow { background:rgba(255,255,255,20); color:#ffffff; font-weight:700; }
    QLabel#stepDone { color:#7ee0a1; }
    QLabel#phaseNow { color:#ffffff; font-weight:700; }
    QFrame#nav { background:rgba(0,0,0,56); border-right:1px solid rgba(255,255,255,23); }
    QFrame#line { background:rgba(255,255,255,23); }
    QFrame#card { background:rgba(255,255,255,13); border:1px solid rgba(255,255,255,31); border-radius:12px; }
    QFrame#card[selected="true"] { background:rgba(77,163,255,31); border-color:#4da3ff; }
    QPushButton { background:rgba(255,255,255,18); border:1px solid rgba(255,255,255,46); border-radius:10px; padding:8px 18px; font-weight:600; }
    QPushButton:hover, QPushButton:focus { border-color:#4da3ff; }
    QPushButton#primary { background:#4da3ff; border-color:#4da3ff; color:#07111d; }
    QPushButton#primary:focus { border-color:#ffffff; }
    QPushButton#danger { background:#f0756b; border-color:#f0756b; color:#1d0807; }
    QPushButton#danger:focus { border-color:#ffffff; }
    QPushButton#primary:disabled, QPushButton#danger:disabled { background:rgba(255,255,255,20); border-color:transparent; color:#6f859d; }
    QPushButton#navButton { background:transparent; border:1px solid transparent; text-align:left; padding:7px 11px; color:#8ba1b9; }
    QPushButton#navButton:focus { border-color:#4da3ff; }
    QPushButton#navButton[current="true"] { background:rgba(255,255,255,20); color:#ffffff; }
    QPushButton#link { background:transparent; border:1px solid transparent; color:#8fc4ff; padding:4px 0; font-weight:400; }
    QCheckBox::indicator, QRadioButton::indicator { width:16px; height:16px; border:2px solid rgba(255,255,255,90); border-radius:5px; }
    QRadioButton::indicator { border-radius:10px; }
    QCheckBox::indicator:checked, QRadioButton::indicator:checked { background:#4da3ff; border-color:#4da3ff; }
    QCheckBox::indicator:focus, QRadioButton::indicator:focus { border-color:#ffffff; }
    QProgressBar { background:rgba(255,255,255,23); border:0; border-radius:4px; max-height:8px; }
    QProgressBar::chunk { background:#4da3ff; border-radius:4px; }
    QPlainTextEdit { border:1px solid rgba(255,255,255,31); border-radius:9px; font-family:monospace; font-size:12px; color:#8fa6be; }
)";

int main(int argc, char **argv)
{
    QApplication app(argc, argv);
    if (app.arguments().size() < 2) return 2;
    const QDir payload(app.arguments()[1]);
    QTranslator translation;
    if (QLocale().language() == QLocale::English && translation.load(payload.filePath("wizard_en_US.qm")))
        app.installTranslator(&translation);
    QFontDatabase::addApplicationFont(payload.filePath("HankenGrotesk.ttf"));
    app.setStyleSheet(STYLE);
    Studio window(payload, app.arguments().contains("--uninstall"));
#ifdef OMNIA_PREVIEW  // solo para capturas: OMNIA_PREVIEW=flujo,paso,archivo.png
    const QStringList shot = qEnvironmentVariable("OMNIA_PREVIEW").split(',');
    if (shot.size() == 3) {
        window.flow = Flow(shot[0].toInt());
        if (window.flow == Remove) window.readPlan();
        window.step = shot[1].toInt();
        window.render();
        window.show();
        QTimer::singleShot(300, &app, [&] { window.grab().save(shot[2]); app.quit(); });
        return app.exec();
    }
#endif
    window.show();
    return app.exec();
}
