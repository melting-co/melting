"""Fitness tests for the outreach module boundary and dependency rules."""

import importlib
import inspect
from pathlib import Path


class TestOutreachModuleBoundary:
    """Verify outreach module does not import melting domain modules
    except Melting-specific files (template_renderer, email_handler)."""

    OUTREACH_ROOT = Path("src/melting/core/outreach")

    MELTING_SPECIFIC_FILES = {
        "template_renderer.py",
        "template_manager.py",
        "channels/email_handler.py",
    }

    FORBIDDEN_DOMAIN_IMPORTS = [
        "melting.core.user_manager",
        "melting.core.company_manager",
        "melting.core.contact_tracking_manager",
        "melting.core.task_manager",
        "melting.core.dao.users_dao",
        "melting.core.dao.companies_dao",
        "melting.connectors.gmail_client",
    ]

    def test_outreach_package_exists(self):
        """outreach/ is a proper Python package."""
        assert self.OUTREACH_ROOT.exists(), "outreach/ package missing"
        assert (self.OUTREACH_ROOT / "__init__.py").exists()

    def test_channels_package_exists(self):
        """outreach/channels/ is a proper Python package."""
        channels = self.OUTREACH_ROOT / "channels"
        assert channels.exists(), "channels/ sub-package missing"
        assert (channels / "__init__.py").exists()

    def test_sequence_manager_is_leaf(self):
        """SequenceManager has no imports from other managers or domain DAOs."""
        mod = importlib.import_module("melting.core.outreach.sequence_manager")
        source = inspect.getsource(mod)
        forbidden = [
            "from melting.core.user_manager",
            "from melting.core.company_manager",
            "from melting.core.outreach.template_manager",
            "from melting.core.outreach.outreach_manager",
            "from melting.core.contact_tracking_manager",
            "from melting.core.dao.users_dao",
            "from melting.core.dao.companies_dao",
        ]
        for pattern in forbidden:
            assert pattern not in source, (
                f"SequenceManager must not import {pattern}"
            )

    def test_channel_protocol_no_melting_imports(self):
        """Channel protocol has zero melting-specific imports."""
        mod = importlib.import_module("melting.core.outreach.channels.protocol")
        source = inspect.getsource(mod)
        assert "from melting" not in source, "protocol.py must not import from melting"
        assert "import melting" not in source, "protocol.py must not import melting"

    def test_channel_registry_no_domain_imports(self):
        """Channel registry only imports from channels sub-package + models."""
        mod = importlib.import_module("melting.core.outreach.channels.registry")
        source = inspect.getsource(mod)
        for forbidden in self.FORBIDDEN_DOMAIN_IMPORTS:
            assert forbidden not in source, f"registry.py must not import {forbidden}"

    def test_core_outreach_files_no_domain_imports(self):
        """Non-Melting-specific outreach files must not import domain modules."""
        outreach_files = list(self.OUTREACH_ROOT.rglob("*.py"))
        assert len(outreach_files) > 0, "No Python files found in outreach/"

        violations = []
        for filepath in outreach_files:
            rel = filepath.relative_to(self.OUTREACH_ROOT)
            if rel.name == "__init__.py":
                continue
            if str(rel) in self.MELTING_SPECIFIC_FILES:
                continue
            # outreach_manager.py is the orchestrator — it CAN import CRM, task_manager
            if rel.name == "outreach_manager.py":
                continue

            source = filepath.read_text()
            for forbidden in self.FORBIDDEN_DOMAIN_IMPORTS:
                if forbidden in source:
                    violations.append(f"{rel}: imports {forbidden}")

        assert not violations, (
            "Domain import violations in outreach module:\n"
            + "\n".join(violations)
        )

    def test_outreach_package_importable(self):
        """The outreach package and key singletons can be imported."""
        from melting.core.outreach import outreach_manager
        from melting.core.outreach import sequence_manager
        from melting.core.outreach import channel_registry

        assert outreach_manager is not None
        assert sequence_manager is not None
        assert channel_registry is not None

    def test_fresh_import_no_circular_errors(self):
        """All outreach sub-modules import without ImportError."""
        modules = [
            "melting.core.outreach",
            "melting.core.outreach.outreach_manager",
            "melting.core.outreach.sequence_manager",
            "melting.core.outreach.channels.protocol",
            "melting.core.outreach.channels.registry",
            "melting.core.outreach.channels.email_handler",
        ]
        for mod_name in modules:
            mod = importlib.import_module(mod_name)
            assert mod is not None, f"Failed to import {mod_name}"


class TestNoCircularDependency:
    """Verify the circular dependency between CRM and OutreachManager is broken."""

    def test_crm_does_not_import_outreach_manager(self):
        """CRM module source has no reference to outreach_manager."""
        import melting.core.contact_tracking_manager as crm_module

        source = inspect.getsource(crm_module)
        assert "outreach_manager" not in source

    def test_crm_imports_sequence_manager(self):
        """CRM imports sequence_manager (leaf dependency) for unenroll."""
        import melting.core.contact_tracking_manager as crm_module

        source = inspect.getsource(crm_module)
        assert "from melting.core.outreach.sequence_manager import sequence_manager" in source

    def test_om_imports_crm_at_top_level(self):
        """OM imports CRM at top level (no lazy import needed)."""
        om_module = importlib.import_module("melting.core.outreach.outreach_manager")

        source = inspect.getsource(om_module)
        assert "from melting.core.contact_tracking_manager import contact_tracking_manager" in source

    def test_om_no_lazy_crm_import(self):
        """OM has no lazy (inside-function) import of CRM."""
        from melting.core.outreach.outreach_manager import OutreachManager

        source = inspect.getsource(OutreachManager)
        assert "from melting.core.contact_tracking_manager" not in source

    def test_fresh_import_no_error(self):
        """Both modules can be freshly imported without ImportError."""
        crm = importlib.import_module("melting.core.contact_tracking_manager")
        om = importlib.import_module("melting.core.outreach.outreach_manager")
        assert crm is not None
        assert om is not None
