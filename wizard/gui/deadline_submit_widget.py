# coding: utf-8
# Author: Leo BRUNEL
# Contact: contact@leobrunel.com

# Python modules
from PyQt6 import QtWidgets, QtCore, QtGui
import logging

# Wizard modules
from wizard.core import deadline
from wizard.core import user
from wizard.core import ocio_utils
from wizard.vars import ressources
from wizard.vars import user_vars

# Wizard gui modules
from wizard.gui import gui_utils

logger = logging.getLogger(__name__)


class deadline_submit_widget(QtWidgets.QDialog):
    def __init__(self, job_name, render=False, parent=None):
        super(deadline_submit_widget, self).__init__()

        self.setWindowIcon(QtGui.QIcon(ressources._wizard_ico_))
        self.setWindowTitle(f"Wizard - Deadline submission")

        self.job_name = job_name
        self.render = render

        self.build_ui()
        self.fill_ui()
        self.connect_functions()
        self.refresh()

    def connect_functions(self):
        self.video_checkbox.stateChanged.connect(self.refresh)
        self.gpu_script_button.clicked.connect(self.browse_gpu_script)
        self.submit_button.clicked.connect(self.apply)
        self.reject_button.clicked.connect(self.reject)

    def refresh(self):
        self.video_widget.setEnabled(self.video_checkbox.isChecked())

    def browse_gpu_script(self):
        gpu_script = QtWidgets.QFileDialog.getOpenFileName(
            self, 'Select GPU script', self.gpu_script_lineEdit.text(), 'Python (*.py)')[0]
        if gpu_script:
            self.gpu_script_lineEdit.setText(gpu_script)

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

        if not self.render:
            self.render_label.setVisible(False)
            self.render_widget.setVisible(False)
            self.video_checkbox.setVisible(False)
            self.video_widget.setVisible(False)
            return

        self.blender_version_combo.addItems(deadline.get_blender_versions())
        self.blender_version_combo.setCurrentText(
            settings_dic['blender_version'])
        self.chunk_size_spinBox.setValue(settings_dic['chunk_size'])
        self.threads_spinBox.setValue(settings_dic['threads'])
        self.gpu_script_lineEdit.setText(settings_dic['gpu_script'])

        color_spaces = ocio_utils.get_OCIO_available_color_spaces() or []
        self.ics_combo.addItems(color_spaces)
        self.ocs_combo.addItems(color_spaces)
        self.ics_combo.setCurrentText(settings_dic['video_ics'])
        self.ocs_combo.setCurrentText(settings_dic['video_ocs'])
        self.video_checkbox.setChecked(settings_dic['video'])

    def apply(self):
        if self.name_lineEdit.text() == '':
            logger.warning('Please enter a job name')
            return
        if self.render and self.blender_version_combo.currentText() == '':
            logger.warning('Please select a Blender version')
            return

        self.settings_dic = deadline.get_default_settings()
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

        if self.render:
            self.settings_dic['blender_version'] = self.blender_version_combo.currentText()
            self.settings_dic['chunk_size'] = self.chunk_size_spinBox.value()
            self.settings_dic['threads'] = self.threads_spinBox.value()
            self.settings_dic['gpu_script'] = self.gpu_script_lineEdit.text()
            self.settings_dic['video'] = self.video_checkbox.isChecked()
            self.settings_dic['video_ics'] = self.ics_combo.currentText()
            self.settings_dic['video_ocs'] = self.ocs_combo.currentText()

            context_dic['blender_version'] = self.settings_dic['blender_version']
            context_dic['chunk_size'] = self.settings_dic['chunk_size']
            context_dic['threads'] = self.settings_dic['threads']
            context_dic['gpu_script'] = self.settings_dic['gpu_script']
            context_dic['video'] = self.settings_dic['video']
            context_dic['video_ics'] = self.settings_dic['video_ics']
            context_dic['video_ocs'] = self.settings_dic['video_ocs']

        # Keep the remembered render settings when submitting another job
        old_context_dic = user.user().get_context(user_vars._deadline_context_)
        if old_context_dic is not None:
            old_context_dic.update(context_dic)
            context_dic = old_context_dic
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

        # Render section

        self.render_label = QtWidgets.QLabel('Render')
        self.render_label.setObjectName('gray_label')
        self.main_layout.addWidget(self.render_label)

        self.render_widget = QtWidgets.QWidget()
        self.render_widget.setObjectName('transparent_widget')
        self.render_layout = QtWidgets.QFormLayout()
        self.render_layout.setContentsMargins(0, 0, 0, 0)
        self.render_layout.setSpacing(4)
        self.render_widget.setLayout(self.render_layout)
        self.main_layout.addWidget(self.render_widget)

        self.blender_version_label = QtWidgets.QLabel('Blender version')
        self.blender_version_label.setMinimumWidth(100)
        self.blender_version_label.setObjectName('gray_label')
        self.blender_version_combo = gui_utils.QComboBox()
        self.render_layout.addRow(self.blender_version_label,
                                  self.blender_version_combo)

        self.chunk_size_label = QtWidgets.QLabel('Frames per task')
        self.chunk_size_label.setObjectName('gray_label')
        self.chunk_size_spinBox = QtWidgets.QSpinBox()
        self.chunk_size_spinBox.setRange(1, 1000)
        self.chunk_size_spinBox.setButtonSymbols(
            QtWidgets.QSpinBox.ButtonSymbols.NoButtons)
        self.render_layout.addRow(self.chunk_size_label,
                                  self.chunk_size_spinBox)

        self.threads_label = QtWidgets.QLabel('Threads')
        self.threads_label.setObjectName('gray_label')
        self.threads_spinBox = QtWidgets.QSpinBox()
        self.threads_spinBox.setRange(0, 256)
        self.threads_spinBox.setSpecialValueText('All')
        self.threads_spinBox.setButtonSymbols(
            QtWidgets.QSpinBox.ButtonSymbols.NoButtons)
        self.render_layout.addRow(self.threads_label, self.threads_spinBox)

        self.gpu_script_label = QtWidgets.QLabel('GPU script')
        self.gpu_script_label.setObjectName('gray_label')
        self.gpu_script_widget = QtWidgets.QWidget()
        self.gpu_script_widget.setObjectName('transparent_widget')
        self.gpu_script_layout = QtWidgets.QHBoxLayout()
        self.gpu_script_layout.setContentsMargins(0, 0, 0, 0)
        self.gpu_script_layout.setSpacing(4)
        self.gpu_script_widget.setLayout(self.gpu_script_layout)
        self.gpu_script_lineEdit = QtWidgets.QLineEdit()
        self.gpu_script_lineEdit.setPlaceholderText('Optional')
        self.gpu_script_layout.addWidget(self.gpu_script_lineEdit)
        self.gpu_script_button = QtWidgets.QPushButton()
        self.gpu_script_button.setIcon(QtGui.QIcon(ressources._folder_icon_))
        self.gpu_script_button.setIconSize(QtCore.QSize(20, 20))
        self.gpu_script_button.setFixedSize(28, 28)
        self.gpu_script_layout.addWidget(self.gpu_script_button)
        self.render_layout.addRow(self.gpu_script_label,
                                  self.gpu_script_widget)

        self.video_checkbox = QtWidgets.QCheckBox(
            'Create video when render is done')
        self.video_checkbox.setObjectName('transparent_widget')
        self.main_layout.addWidget(self.video_checkbox)

        self.video_widget = QtWidgets.QWidget()
        self.video_widget.setObjectName('transparent_widget')
        self.video_layout = QtWidgets.QFormLayout()
        self.video_layout.setContentsMargins(0, 0, 0, 0)
        self.video_layout.setSpacing(4)
        self.video_widget.setLayout(self.video_layout)
        self.main_layout.addWidget(self.video_widget)

        self.ics_label = QtWidgets.QLabel('Input color space')
        self.ics_label.setMinimumWidth(100)
        self.ics_label.setObjectName('gray_label')
        self.ics_combo = gui_utils.QComboBox()
        self.video_layout.addRow(self.ics_label, self.ics_combo)

        self.ocs_label = QtWidgets.QLabel('Output color space')
        self.ocs_label.setObjectName('gray_label')
        self.ocs_combo = gui_utils.QComboBox()
        self.video_layout.addRow(self.ocs_label, self.ocs_combo)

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
