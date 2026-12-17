# coding: utf-8
# Author: Leo BRUNEL
# Contact: contact@leobrunel.com

# Python modules
from PyQt6 import QtWidgets, QtCore, QtGui
import logging

# Wizard modules
from wizard.core import deadline
from wizard.core import user
from wizard.vars import ressources
from wizard.vars import user_vars

# Wizard gui modules
from wizard.gui import gui_utils

logger = logging.getLogger(__name__)


class deadline_submit_widget(QtWidgets.QDialog):
    def __init__(self, job_name, parent=None):
        super(deadline_submit_widget, self).__init__()

        self.setWindowIcon(QtGui.QIcon(ressources._wizard_ico_))
        self.setWindowTitle(f"Wizard - Deadline submission")

        self.job_name = job_name

        self.build_ui()
        self.fill_ui()
        self.connect_functions()

    def connect_functions(self):
        self.submit_button.clicked.connect(self.apply)
        self.reject_button.clicked.connect(self.reject)

    def fill_ui(self):
        settings_dic = deadline.get_default_settings(self.job_name)
        context_dic = user.user().get_context(user_vars._deadline_context_)
        if context_dic is not None:
            settings_dic.update(context_dic)

        pools = deadline.get_pools()
        if len(pools) == 0:
            pools = ['none']
        groups = deadline.get_groups()
        if len(groups) == 0:
            groups = ['none']

        self.pool_combo.addItems(pools)
        self.secondary_pool_combo.addItem('')
        self.secondary_pool_combo.addItems(pools)
        self.group_combo.addItems(groups)

        self.name_lineEdit.setText(settings_dic['name'])
        self.batch_name_lineEdit.setText(settings_dic['batch_name'])
        self.comment_textEdit.setText(settings_dic['comment'])
        self.pool_combo.setCurrentText(settings_dic['pool'])
        self.secondary_pool_combo.setCurrentText(
            settings_dic['secondary_pool'])
        self.group_combo.setCurrentText(settings_dic['group'])
        self.priority_spinBox.setValue(settings_dic['priority'])
        self.machine_limit_spinBox.setValue(settings_dic['machine_limit'])
        self.suspended_checkbox.setChecked(settings_dic['suspended'])

    def apply(self):
        if self.name_lineEdit.text() == '':
            logger.warning('Please enter a job name')
            return

        self.settings_dic = dict()
        self.settings_dic['name'] = self.name_lineEdit.text()
        self.settings_dic['batch_name'] = self.batch_name_lineEdit.text()
        self.settings_dic['comment'] = self.comment_textEdit.toPlainText()
        self.settings_dic['pool'] = self.pool_combo.currentText()
        self.settings_dic['secondary_pool'] = self.secondary_pool_combo.currentText()
        self.settings_dic['group'] = self.group_combo.currentText()
        self.settings_dic['priority'] = self.priority_spinBox.value()
        self.settings_dic['machine_limit'] = self.machine_limit_spinBox.value()
        self.settings_dic['suspended'] = self.suspended_checkbox.isChecked()

        # Remember the farm settings for the next submissions,
        # the job name, batch name and comment are specific to each job
        context_dic = dict()
        context_dic['pool'] = self.settings_dic['pool']
        context_dic['secondary_pool'] = self.settings_dic['secondary_pool']
        context_dic['group'] = self.settings_dic['group']
        context_dic['priority'] = self.settings_dic['priority']
        context_dic['machine_limit'] = self.settings_dic['machine_limit']
        context_dic['suspended'] = self.settings_dic['suspended']
        user.user().add_context(user_vars._deadline_context_, context_dic)

        self.accept()

    def build_ui(self):
        self.setMinimumWidth(400)
        self.main_layout = QtWidgets.QVBoxLayout()
        self.main_layout.setSpacing(12)
        self.setLayout(self.main_layout)

        self.header_widget = QtWidgets.QWidget()
        self.header_widget.setObjectName('transparent_widget')
        self.header_layout = QtWidgets.QHBoxLayout()
        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.setSpacing(8)
        self.header_widget.setLayout(self.header_layout)
        self.main_layout.addWidget(self.header_widget)

        self.header_text = QtWidgets.QLabel(
            "Please set the Deadline job settings")
        self.header_layout.addWidget(self.header_text)

        self.header_layout.addSpacerItem(QtWidgets.QSpacerItem(
            0, 0, QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed))

        # Job section

        self.job_label = QtWidgets.QLabel('Job')
        self.job_label.setObjectName('gray_label')
        self.main_layout.addWidget(self.job_label)

        self.job_widget = QtWidgets.QWidget()
        self.job_widget.setObjectName('transparent_widget')
        self.job_layout = QtWidgets.QFormLayout()
        self.job_layout.setContentsMargins(0, 0, 0, 0)
        self.job_layout.setSpacing(4)
        self.job_widget.setLayout(self.job_layout)
        self.main_layout.addWidget(self.job_widget)

        self.name_label = QtWidgets.QLabel('Name')
        self.name_label.setMinimumWidth(100)
        self.name_label.setObjectName('gray_label')
        self.name_lineEdit = QtWidgets.QLineEdit()
        self.job_layout.addRow(self.name_label, self.name_lineEdit)

        self.batch_name_label = QtWidgets.QLabel('Batch name')
        self.batch_name_label.setObjectName('gray_label')
        self.batch_name_lineEdit = QtWidgets.QLineEdit()
        self.batch_name_lineEdit.setPlaceholderText('Optional')
        self.job_layout.addRow(self.batch_name_label,
                               self.batch_name_lineEdit)

        # Farm section

        self.farm_label = QtWidgets.QLabel('Farm')
        self.farm_label.setObjectName('gray_label')
        self.main_layout.addWidget(self.farm_label)

        self.farm_widget = QtWidgets.QWidget()
        self.farm_widget.setObjectName('transparent_widget')
        self.farm_layout = QtWidgets.QFormLayout()
        self.farm_layout.setContentsMargins(0, 0, 0, 0)
        self.farm_layout.setSpacing(4)
        self.farm_widget.setLayout(self.farm_layout)
        self.main_layout.addWidget(self.farm_widget)

        self.pool_label = QtWidgets.QLabel('Pool')
        self.pool_label.setMinimumWidth(100)
        self.pool_label.setObjectName('gray_label')
        self.pool_combo = gui_utils.QComboBox()
        self.farm_layout.addRow(self.pool_label, self.pool_combo)

        self.secondary_pool_label = QtWidgets.QLabel('Secondary pool')
        self.secondary_pool_label.setObjectName('gray_label')
        self.secondary_pool_combo = gui_utils.QComboBox()
        self.farm_layout.addRow(self.secondary_pool_label,
                                self.secondary_pool_combo)

        self.group_label = QtWidgets.QLabel('Group')
        self.group_label.setObjectName('gray_label')
        self.group_combo = gui_utils.QComboBox()
        self.farm_layout.addRow(self.group_label, self.group_combo)

        self.priority_label = QtWidgets.QLabel('Priority')
        self.priority_label.setObjectName('gray_label')
        self.priority_spinBox = QtWidgets.QSpinBox()
        self.priority_spinBox.setRange(0, 100)
        self.priority_spinBox.setButtonSymbols(
            QtWidgets.QSpinBox.ButtonSymbols.NoButtons)
        self.farm_layout.addRow(self.priority_label, self.priority_spinBox)

        self.machine_limit_label = QtWidgets.QLabel('Machine limit')
        self.machine_limit_label.setObjectName('gray_label')
        self.machine_limit_spinBox = QtWidgets.QSpinBox()
        self.machine_limit_spinBox.setRange(0, 1000)
        self.machine_limit_spinBox.setSpecialValueText('Unlimited')
        self.machine_limit_spinBox.setButtonSymbols(
            QtWidgets.QSpinBox.ButtonSymbols.NoButtons)
        self.farm_layout.addRow(self.machine_limit_label,
                                self.machine_limit_spinBox)

        self.suspended_checkbox = QtWidgets.QCheckBox('Submit suspended')
        self.suspended_checkbox.setObjectName('transparent_widget')
        self.main_layout.addWidget(self.suspended_checkbox)

        # Comment section

        self.comment_textEdit = QtWidgets.QTextEdit('')
        self.comment_textEdit.setPlaceholderText("Your comment")
        self.comment_textEdit.setFixedHeight(60)
        self.main_layout.addWidget(self.comment_textEdit)

        # Buttons sections

        self.buttons_widget = QtWidgets.QWidget()
        self.buttons_widget.setObjectName('transparent_widget')
        self.buttons_layout = QtWidgets.QHBoxLayout()
        self.buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.buttons_layout.setSpacing(4)
        self.buttons_widget.setLayout(self.buttons_layout)
        self.main_layout.addWidget(self.buttons_widget)

        self.buttons_layout.addSpacerItem(QtWidgets.QSpacerItem(
            0, 0, QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed))

        self.reject_button = QtWidgets.QPushButton('Cancel')
        self.reject_button.setDefault(False)
        self.reject_button.setAutoDefault(False)
        self.buttons_layout.addWidget(self.reject_button)

        self.submit_button = QtWidgets.QPushButton('Submit')
        self.submit_button.setObjectName('blue_button')
        self.submit_button.setDefault(True)
        self.submit_button.setAutoDefault(True)
        self.buttons_layout.addWidget(self.submit_button)
